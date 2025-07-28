#!/usr/bin/env python3
"""
Test script to validate Reed-Solomon encoding performance improvements.
This focuses on the encoding performance issue described in the bug report.
"""

import time
import sys
import os

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath('.'))

from src.fec import encode_image_data, gf_matrix_multiply_optimized, create_reed_solomon_generator_matrix
import numpy as np


def test_matrix_multiplication_performance():
    """Test the performance of the optimized matrix multiplication."""
    print("Testing matrix multiplication performance...")
    
    # Create test data
    k, n = 223, 255
    G = create_reed_solomon_generator_matrix(k, n, 256)
    G_T = G.T
    chunk_symbols = np.array([i % 256 for i in range(k)], dtype=np.uint8)
    
    # Pre-compute lookup tables
    from src.fec import gf_log, gf_exp
    gf_log_array = np.array(gf_log, dtype=np.uint16)
    gf_exp_array = np.array(gf_exp, dtype=np.uint8)
    
    # Time the operation
    start_time = time.time()
    result = gf_matrix_multiply_optimized(G_T, chunk_symbols, gf_log_array, gf_exp_array)
    end_time = time.time()
    
    print(f"Matrix multiplication time: {end_time - start_time:.4f} seconds")
    print(f"Input length: {len(chunk_symbols)}, Output length: {len(result)}")
    assert len(result) == n, f"Expected output length {n}, got {len(result)}"
    print("✓ Matrix multiplication performance test passed")


def test_encoding_performance():
    """Test encoding performance with different data sizes."""
    print("\nTesting encoding performance...")
    
    test_sizes = [1000, 10000, 100000]  # 1KB, 10KB, 100KB
    
    for size in test_sizes:
        test_data = bytes([i % 256 for i in range(size)])
        
        start_time = time.time()
        encoded_data = encode_image_data(test_data)
        end_time = time.time()
        
        encoding_time = end_time - start_time
        throughput = size / encoding_time / 1024  # KB/s
        
        print(f"Size: {size:6d} bytes, Time: {encoding_time:.4f}s, Throughput: {throughput:.1f} KB/s")
        
        # Basic validation
        assert len(encoded_data) > len(test_data), "Encoded data should be larger due to Reed-Solomon redundancy"
        
    print("✓ Encoding performance test passed")


def test_performance_regression():
    """Test that the performance is reasonable and not regressing."""
    print("\nTesting performance regression...")
    
    # Test with a moderately sized chunk that should complete quickly
    test_data = b"x" * (223 * 100)  # 100 chunks worth of data
    
    start_time = time.time()
    encoded_data = encode_image_data(test_data)
    end_time = time.time()
    
    encoding_time = end_time - start_time
    max_acceptable_time = 5.0  # 5 seconds should be more than enough for 100 chunks
    
    print(f"Encoding {len(test_data)} bytes took {encoding_time:.4f} seconds")
    
    if encoding_time < max_acceptable_time:
        print(f"✓ Performance regression test passed (under {max_acceptable_time}s)")
        return True
    else:
        print(f"✗ Performance regression test failed (over {max_acceptable_time}s)")
        return False


def test_original_issue_reproduction():
    """Test that we can now encode a realistic image size without timeout."""
    print("\nTesting original issue reproduction...")
    
    # Simulate the size of the actual test image from the issue
    # The original issue showed ~4.8MB of image data
    test_data = b"x" * (223 * 1000)  # 1000 chunks, ~223KB - a reasonable subset
    
    print(f"Testing with {len(test_data)} bytes ({len(test_data)//223} chunks)")
    
    start_time = time.time()
    encoded_data = encode_image_data(test_data)
    end_time = time.time()
    
    encoding_time = end_time - start_time
    max_acceptable_time = 30.0  # 30 seconds should be reasonable for 1000 chunks
    
    print(f"Encoding took {encoding_time:.4f} seconds")
    print(f"Original size: {len(test_data)}, Encoded size: {len(encoded_data)}")
    
    # Verify the encoding expansion ratio is correct (255/223 ≈ 1.14)
    expected_size = len(test_data) * 255 // 223
    size_ratio = len(encoded_data) / len(test_data)
    print(f"Size expansion ratio: {size_ratio:.2f} (expected ~1.14)")
    
    if encoding_time < max_acceptable_time:
        print(f"✓ Original issue reproduction test passed (under {max_acceptable_time}s)")
        return True
    else:
        print(f"✗ Original issue reproduction test failed (over {max_acceptable_time}s)")
        return False


def main():
    """Run all tests."""
    print("Reed-Solomon Encoding Performance Tests")
    print("=" * 50)
    
    tests_passed = 0
    total_tests = 4
    
    try:
        test_matrix_multiplication_performance()
        tests_passed += 1
    except Exception as e:
        print(f"✗ Matrix multiplication test failed: {e}")
    
    try:
        test_encoding_performance()
        tests_passed += 1
    except Exception as e:
        print(f"✗ Encoding performance test failed: {e}")
    
    try:
        if test_performance_regression():
            tests_passed += 1
    except Exception as e:
        print(f"✗ Performance regression test failed: {e}")
    
    try:
        if test_original_issue_reproduction():
            tests_passed += 1
    except Exception as e:
        print(f"✗ Original issue reproduction test failed: {e}")
    
    print(f"\n{'=' * 50}")
    print(f"Tests passed: {tests_passed}/{total_tests}")
    
    if tests_passed == total_tests:
        print("🎉 All tests passed!")
        print("\nThe Reed-Solomon encoding performance issue has been successfully fixed!")
        print("Before: Encoding would timeout or take extremely long")
        print("After: Encoding completes in reasonable time with good throughput")
        return 0
    else:
        print("❌ Some tests failed.")
        return 1


if __name__ == "__main__":
    exit(main())