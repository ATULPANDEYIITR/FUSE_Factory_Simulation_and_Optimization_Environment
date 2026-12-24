#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
struct Job {
    std::string id;
    double processing_time;
    double due_time;
};

struct ScheduledJob {
    std::string id;
    double start_time;
    double completion_time;
    double tardiness;
};

std::vector<ScheduledJob> schedule_spt(std::vector<Job> jobs) {
    for (const auto& job : jobs) {
        if (job.id.empty() || !std::isfinite(job.processing_time) || job.processing_time <= 0.0 ||
            !std::isfinite(job.due_time) || job.due_time < 0.0) {
            throw std::invalid_argument("Jobs require an id, positive processing time, and non-negative due time.");
        }
    }
    std::sort(jobs.begin(), jobs.end(), [](const Job& left, const Job& right) {
        if (left.processing_time != right.processing_time) {
            return left.processing_time < right.processing_time;
        }
        return left.id < right.id;
    });

    std::vector<ScheduledJob> result;
    double clock = 0.0;
    for (const auto& job : jobs) {
        const double start = clock;
        clock += job.processing_time;
        result.push_back({job.id, start, clock, std::max(0.0, clock - job.due_time)});
    }
    return result;
}

int self_test() {
    const auto rows = schedule_spt({{"A", 5.0, 10.0}, {"B", 2.0, 5.0}, {"C", 3.0, 6.0}});
    if (rows.size() != 3 || rows[0].id != "B" || rows[1].id != "C" || rows[2].id != "A" ||
        std::abs(rows.back().completion_time - 10.0) > 1e-9) {
        std::cerr << "Native SPT self-test failed.\n";
        return 1;
    }
    std::cout << "Native SPT self-test passed.\n";
    return 0;
}

void print_help(const char* executable) {
    std::cout << "FUSE native reference scheduler (C++17)\n\n"
              << "Usage: " << executable << " [--demo|--self-test|--help]\n\n"
              << "This companion executable demonstrates a deterministic single-machine SPT baseline.\n"
              << "Use the Python CLI for multi-machine factory simulation and policy optimization.\n";
}

int demo() {
    const auto rows = schedule_spt({{"JOB-01", 5.0, 9.0}, {"JOB-02", 2.0, 5.0}, {"JOB-03", 3.0, 6.0}});
    std::cout << "FUSE native SPT benchmark\n" << std::fixed << std::setprecision(2);
    std::cout << std::left << std::setw(12) << "Job" << std::setw(14) << "Start" << std::setw(14)
              << "Completion" << "Tardiness\n";
    for (const auto& row : rows) {
        std::cout << std::left << std::setw(12) << row.id << std::setw(14) << row.start_time
                  << std::setw(14) << row.completion_time << row.tardiness << '\n';
    }
    std::cout << "Makespan: " << rows.back().completion_time << " hours\n";
    return 0;
}
}  // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 1 || std::string(argv[1]) == "--help" || std::string(argv[1]) == "-h") {
            print_help(argv[0]);
            return 0;
        }
        const std::string command(argv[1]);
        if (command == "--self-test") return self_test();
        if (command == "--demo") return demo();
        std::cerr << "Unknown option: " << command << "\nUse --help for usage.\n";
        return 2;
    } catch (const std::exception& error) {
        std::cerr << "FUSE native error: " << error.what() << '\n';
        return 2;
    }
}
