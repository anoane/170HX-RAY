/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Optional GA100 CUDA stress worker. Exact-card and thermal gates live in the
 * Python parent; this worker independently verifies that CUDA sees one device
 * with the expected PCI BDF. No MMIO, clock, power, firmware or fuse writes. */
#include <cuda_runtime.h>

#include <algorithm>
#include <cctype>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

using Clock = std::chrono::steady_clock;

static volatile sig_atomic_t stopped = 0;

static void on_signal(int) { stopped = 1; }

static bool okay(cudaError_t result, const char *what) {
  if (result == cudaSuccess)
    return true;
  std::fprintf(stderr, "%s: %s\n", what, cudaGetErrorString(result));
  return false;
}

static double elapsed(Clock::time_point start) {
  return std::chrono::duration<double>(Clock::now() - start).count();
}

__device__ static uint32_t value(uint64_t at, uint32_t block, uint32_t phase,
                                 uint32_t flip) {
  uint32_t x = static_cast<uint32_t>(at) * 0x9e3779b1u;
  x ^= static_cast<uint32_t>(at >> 32) * 0x85ebca77u;
  x ^= block * 0xc2b2ae3du ^ phase * 0x27d4eb2fu;
  x ^= x >> 15;
  x *= 0x85ebca77u;
  x ^= x >> 13;
  return x ^ flip;
}

__global__ static void fill(uint32_t *buffer, uint64_t words, uint32_t block,
                            uint32_t phase, uint32_t flip) {
  uint64_t at = blockIdx.x * blockDim.x + threadIdx.x;
  uint64_t stride = gridDim.x * blockDim.x;
  for (; at < words; at += stride)
    buffer[at] = value(at, block, phase, flip);
}

__global__ static void check(const uint32_t *buffer, uint64_t words,
                             uint32_t block, uint32_t phase, uint32_t flip,
                             unsigned long long *wrong) {
  uint64_t at = blockIdx.x * blockDim.x + threadIdx.x;
  uint64_t stride = gridDim.x * blockDim.x;
  unsigned long long local = 0;
  for (; at < words; at += stride)
    local += buffer[at] != value(at, block, phase, flip);
  if (local)
    atomicAdd(wrong, local);
}

struct Chunk {
  uint32_t *ptr;
  size_t bytes;
};

static bool launch_fill(const Chunk &chunk, uint32_t block, uint32_t phase,
                        uint32_t flip) {
  fill<<<1024, 256>>>(chunk.ptr, chunk.bytes / 4, block, phase, flip);
  return okay(cudaGetLastError(), "memory fill launch");
}

static bool launch_check(const Chunk &chunk, uint32_t block, uint32_t phase,
                         uint32_t flip, unsigned long long *counter) {
  check<<<1024, 256>>>(chunk.ptr, chunk.bytes / 4, block, phase, flip, counter);
  return okay(cudaGetLastError(), "memory check launch");
}

static int memory_test(int seconds, uint64_t max_bytes) {
  constexpr size_t spare = 384ULL << 20;
  constexpr size_t chunk_size = 512ULL << 20;
  constexpr size_t minimum = 64ULL << 20;
  size_t free_bytes = 0, total_bytes = 0;
  if (!okay(cudaMemGetInfo(&free_bytes, &total_bytes), "memory census") ||
      free_bytes <= spare + 2 * minimum)
    return 2;
  uint64_t remaining = free_bytes - spare;
  if (max_bytes)
    remaining = std::min(remaining, max_bytes);
  std::vector<Chunk> chunks;
  while (remaining >= minimum && !stopped) {
    size_t size = static_cast<size_t>(
        std::min<uint64_t>(remaining, chunk_size) / minimum * minimum);
    uint32_t *ptr = nullptr;
    if (cudaMalloc(&ptr, size) != cudaSuccess) {
      cudaGetLastError();
      break;
    }
    chunks.push_back({ptr, size});
    remaining -= size;
  }
  if (chunks.size() < 2) {
    std::fprintf(stderr, "less than two 64-MiB HBM chunks are allocatable\n");
    for (const Chunk &chunk : chunks)
      cudaFree(chunk.ptr);
    return 2;
  }
  unsigned long long *device_counts = nullptr;
  if (!okay(cudaMalloc(&device_counts, 3 * sizeof(unsigned long long)),
            "memory counter allocation"))
    return 2;
  uint64_t tested = 0;
  for (const Chunk &chunk : chunks)
    tested += chunk.bytes;
  const uint32_t hold_phase = 0x5eedu;
  if (!launch_fill(chunks[0], 0, hold_phase, 0) ||
      !okay(cudaDeviceSynchronize(), "retention fill"))
    return 2;
  std::printf("{\"kind\":\"started\",\"mode\":\"memory\","
              "\"tested_bytes\":%llu}\n",
              static_cast<unsigned long long>(tested));
  std::fflush(stdout);
  unsigned long long first_total = 0, second_total = 0, held_total = 0;
  int passes = 0;
  auto start = Clock::now();
  auto last_report = start;
  while (!stopped && (passes == 0 || elapsed(start) < seconds)) {
    unsigned long long counts[3] = {0, 0, 0};
    uint32_t flip = (passes & 1) ? 0xffffffffu : 0;
    uint32_t phase = static_cast<uint32_t>(passes / 2 + 1);
    if (!okay(cudaMemset(device_counts, 0, sizeof(counts)), "clear counters"))
      return 2;
    for (size_t i = 1; i < chunks.size(); ++i)
      if (!launch_fill(chunks[i], static_cast<uint32_t>(i), phase, flip))
        return 2;
    for (size_t i = 1; i < chunks.size(); ++i)
      if (!launch_check(chunks[i], static_cast<uint32_t>(i), phase, flip,
                        device_counts))
        return 2;
    for (size_t i = 1; i < chunks.size(); ++i)
      if (!launch_check(chunks[i], static_cast<uint32_t>(i), phase, flip,
                        device_counts + 1))
        return 2;
    if (!launch_check(chunks[0], 0, hold_phase, 0, device_counts + 2) ||
        !okay(cudaMemcpy(counts, device_counts, sizeof(counts),
                         cudaMemcpyDeviceToHost),
              "memory counter read"))
      return 2;
    first_total += counts[0];
    second_total += counts[1];
    held_total += counts[2];
    ++passes;
    if (passes == 1 || counts[0] || counts[1] || counts[2] ||
        std::chrono::duration<double>(Clock::now() - last_report).count() >=
            1.0) {
      std::printf("{\"kind\":\"pass\",\"mode\":\"memory\","
                  "\"pass\":%d,\"first_wrong\":%llu,"
                  "\"second_wrong\":%llu,\"retention_wrong\":%llu}\n",
                  passes, counts[0], counts[1], counts[2]);
      std::fflush(stdout);
      last_report = Clock::now();
    }
    if (counts[0] || counts[1] || counts[2])
      break;
  }
  std::printf("{\"kind\":\"summary\",\"mode\":\"memory\","
              "\"passes\":%d,\"tested_bytes\":%llu,\"errors\":%llu,"
              "\"first_wrong\":%llu,\"second_wrong\":%llu,"
              "\"retention_wrong\":%llu,\"seconds\":%.3f}\n",
              passes, static_cast<unsigned long long>(tested),
              first_total + second_total + held_total, first_total,
              second_total, held_total, elapsed(start));
  std::fflush(stdout);
  for (const Chunk &chunk : chunks)
    cudaFree(chunk.ptr);
  cudaFree(device_counts);
  return stopped || first_total || second_total || held_total ? 2 : 0;
}

__global__ static void fp64_load(const double *seed, uint64_t *result,
                                 unsigned int turns) {
  unsigned int lane = threadIdx.x;
  double m = seed[lane], x = static_cast<double>(lane) / 257.0;
  double y = static_cast<double>(lane + 1) / 263.0;
  for (unsigned int i = 0; i < turns; ++i) {
    x = fma(x, 0.7501, m);
    y = fma(y, 0.8123, m * 0.5);
  }
  result[blockIdx.x * blockDim.x + lane] =
      __double_as_longlong(x) ^ (__double_as_longlong(y) * 3ULL);
}

static int fp64_test(int seconds, int sms) {
  constexpr int lanes = 256;
  constexpr unsigned int turns = 4096;
  const int groups = std::max(3, sms * 8);
  double seed_host[lanes];
  for (int i = 0; i < lanes; ++i)
    seed_host[i] = 0.01 + static_cast<double>(i) / 1024.0;
  double *seed = nullptr;
  uint64_t *device_results = nullptr;
  const size_t result_bytes =
      static_cast<size_t>(groups) * lanes * sizeof(uint64_t);
  std::vector<uint64_t> output(static_cast<size_t>(groups) * lanes);
  if (!okay(cudaMalloc(&seed, sizeof(seed_host)), "FP64 input allocation") ||
      !okay(cudaMalloc(&device_results, result_bytes),
            "FP64 output allocation") ||
      !okay(cudaMemcpy(seed, seed_host, sizeof(seed_host),
                       cudaMemcpyHostToDevice),
            "FP64 input copy"))
    return 2;
  std::printf("{\"kind\":\"started\",\"mode\":\"fp64\","
              "\"groups\":%d}\n",
              groups);
  std::fflush(stdout);
  unsigned long long errors = 0;
  int passes = 0;
  auto start = Clock::now();
  auto last_report = start;
  while (!stopped && (passes == 0 || elapsed(start) < seconds)) {
    fp64_load<<<groups, lanes>>>(seed, device_results, turns);
    if (!okay(cudaGetLastError(), "FP64 load launch") ||
        !okay(cudaMemcpy(output.data(), device_results, result_bytes,
                         cudaMemcpyDeviceToHost),
              "FP64 result copy"))
      return 2;
    unsigned long long bad = 0;
    for (int group = 1; group < groups; ++group)
      for (int lane = 0; lane < lanes; ++lane)
        bad +=
            output[static_cast<size_t>(group) * lanes + lane] != output[lane];
    errors += bad;
    ++passes;
    if (passes == 1 || bad ||
        std::chrono::duration<double>(Clock::now() - last_report).count() >=
            1.0) {
      std::printf("{\"kind\":\"pass\",\"mode\":\"fp64\","
                  "\"pass\":%d,\"consensus_wrong\":%llu}\n",
                  passes, bad);
      std::fflush(stdout);
      last_report = Clock::now();
    }
    if (bad)
      break;
  }
  std::printf("{\"kind\":\"summary\",\"mode\":\"fp64\","
              "\"passes\":%d,\"tested_bytes\":%llu,\"errors\":%llu,"
              "\"groups\":%d,\"lanes\":%d,\"fma_per_lane\":%u,"
              "\"seconds\":%.3f}\n",
              passes, static_cast<unsigned long long>(result_bytes), errors,
              groups, lanes, turns * 2, elapsed(start));
  std::fflush(stdout);
  cudaFree(seed);
  cudaFree(device_results);
  return stopped || errors ? 2 : 0;
}

int main(int argc, char **argv) {
  if (argc != 5) {
    std::fprintf(stderr,
                 "use: worker BDF memory|fp64|memory,fp64 seconds max_bytes\n");
    return 2;
  }
  const std::string expected(argv[1]);
  const std::string modes(argv[2]);
  char *end = nullptr;
  long seconds = std::strtol(argv[3], &end, 10);
  if (*end || seconds < 1 || seconds > 7200)
    return 2;
  unsigned long long max_bytes = std::strtoull(argv[4], &end, 10);
  if (*end || max_bytes > (96ULL << 30))
    return 2;
  if (modes != "memory" && modes != "fp64" && modes != "memory,fp64")
    return 2;
  std::signal(SIGTERM, on_signal);
  std::signal(SIGINT, on_signal);
  int count = 0;
  if (!okay(cudaGetDeviceCount(&count), "CUDA census") || count != 1 ||
      !okay(cudaSetDevice(0), "CUDA card selection"))
    return 2;
  char actual[32] = {};
  if (!okay(cudaDeviceGetPCIBusId(actual, sizeof(actual), 0), "CUDA BDF"))
    return 2;
  std::string got(actual);
  std::transform(got.begin(), got.end(), got.begin(), ::tolower);
  if (got.find(':') == 8 && got.substr(0, 4) == "0000")
    got.erase(0, 4);
  if (got != expected) {
    std::fprintf(stderr, "CUDA BDF does not match the requested card\n");
    return 2;
  }
  cudaDeviceProp property{};
  if (!okay(cudaGetDeviceProperties(&property, 0), "CUDA properties") ||
      property.major != 8 || property.minor != 0) {
    std::fprintf(stderr, "CUDA card is not GA100 sm_80\n");
    return 2;
  }
  std::printf("{\"kind\":\"identity\",\"bdf\":\"%s\","
              "\"sm_count\":%d,\"total_global_mem_bytes\":%llu}\n",
              actual, property.multiProcessorCount,
              static_cast<unsigned long long>(property.totalGlobalMem));
  std::fflush(stdout);
  if (modes == "memory" || modes == "memory,fp64")
    if (memory_test(static_cast<int>(seconds), max_bytes))
      return 2;
  if (modes == "fp64" || modes == "memory,fp64")
    if (fp64_test(static_cast<int>(seconds), property.multiProcessorCount))
      return 2;
  return 0;
}
