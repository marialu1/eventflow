#!/bin/bash
#
# EventFlow Test Runner - Non-E2E Tests
# Run unit, integration, and smoke tests
#
# Usage:
#   ./run_tests.sh              # Run all tests
#   ./run_tests.sh --smoke      # Run smoke tests only (fastest)
#   ./run_tests.sh --unit       # Run unit tests only
#   ./run_tests.sh --integration # Run integration tests only
#   ./run_tests.sh --coverage   # Run with coverage report
#   ./run_tests.sh --help       # Show this help
#

set -e  # Exit on error

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PYTEST="./venv/bin/pytest"
TEST_DIR="tests"

# Print banner
print_banner() {
    echo -e "${BLUE}╔════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║   EventFlow Test Runner (Non-E2E)     ║${NC}"
    echo -e "${BLUE}╚════════════════════════════════════════╝${NC}"
    echo ""
}

# Print help
print_help() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  --smoke          Run smoke tests only (backend health, API endpoints)"
    echo "  --unit           Run unit tests only (email, memory)"
    echo "  --integration    Run integration tests only (vendor, full app, meetings)"
    echo "  --coverage       Run all tests with coverage report"
    echo "  --verbose, -v    Verbose output"
    echo "  --help, -h       Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                    # Run all non-E2E tests"
    echo "  $0 --smoke            # Quick smoke test (30 seconds)"
    echo "  $0 --unit --verbose   # Run unit tests with verbose output"
    echo ""
}

# Check if backend is running
check_backend() {
    echo -e "${YELLOW}⏳ Checking if backend is running...${NC}"
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Backend is running${NC}"
        echo ""
        return 0
    else
        echo -e "${RED}❌ Backend is not running${NC}"
        echo -e "${YELLOW}   Run: ./start_backend.sh${NC}"
        echo ""
        exit 1
    fi
}

# Run tests
run_tests() {
    local test_type=$1
    local pytest_args="-v"
    local description=""

    case $test_type in
        smoke)
            description="Smoke Tests (Critical Path Validation)"
            pytest_args="$pytest_args -m smoke $TEST_DIR/smoke/"
            ;;
        unit)
            description="Unit Tests (Fast, Isolated)"
            pytest_args="$pytest_args $TEST_DIR/unit/"
            ;;
        integration)
            description="Integration Tests (Multi-Component)"
            pytest_args="$pytest_args $TEST_DIR/integration/"
            ;;
        coverage)
            description="All Tests with Coverage"
            pytest_args="$pytest_args --cov=backend --cov=utils --cov-report=html --cov-report=term $TEST_DIR/unit/ $TEST_DIR/integration/ $TEST_DIR/smoke/"
            ;;
        all)
            description="All Non-E2E Tests"
            pytest_args="$pytest_args $TEST_DIR/unit/ $TEST_DIR/integration/ $TEST_DIR/smoke/"
            ;;
        *)
            echo -e "${RED}❌ Unknown test type: $test_type${NC}"
            exit 1
            ;;
    esac

    echo -e "${BLUE}▶ Running: $description${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""

    # Add verbose flag if requested
    if [ "$VERBOSE" = true ]; then
        pytest_args="$pytest_args -vv"
    fi

    # Run pytest
    if $PYTEST $pytest_args; then
        echo ""
        echo -e "${GREEN}✅ $description PASSED${NC}"
        return 0
    else
        echo ""
        echo -e "${RED}❌ $description FAILED${NC}"
        return 1
    fi
}

# Main script
main() {
    print_banner

    # Parse arguments
    TEST_TYPE="all"
    VERBOSE=false

    while [[ $# -gt 0 ]]; do
        case $1 in
            --smoke)
                TEST_TYPE="smoke"
                shift
                ;;
            --unit)
                TEST_TYPE="unit"
                shift
                ;;
            --integration)
                TEST_TYPE="integration"
                shift
                ;;
            --coverage)
                TEST_TYPE="coverage"
                shift
                ;;
            --verbose|-v)
                VERBOSE=true
                shift
                ;;
            --help|-h)
                print_help
                exit 0
                ;;
            *)
                echo -e "${RED}❌ Unknown option: $1${NC}"
                echo ""
                print_help
                exit 1
                ;;
        esac
    done

    # Check if backend is running (skip for unit tests)
    if [ "$TEST_TYPE" != "unit" ]; then
        check_backend
    fi

    # Run tests
    run_tests "$TEST_TYPE"

    # Show coverage report location if coverage was run
    if [ "$TEST_TYPE" = "coverage" ]; then
        echo ""
        echo -e "${BLUE}📊 Coverage report: htmlcov/index.html${NC}"
        echo -e "${BLUE}   Open with: open htmlcov/index.html (macOS) or xdg-open htmlcov/index.html (Linux)${NC}"
    fi

    echo ""
    echo -e "${GREEN}╔════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║         All Tests Completed! 🎉        ║${NC}"
    echo -e "${GREEN}╚════════════════════════════════════════╝${NC}"
    echo ""
}

# Run main function
main "$@"
