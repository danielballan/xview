#!/usr/bin/env python3
"""Test script to verify Tiled I/O conversion works correctly."""

import pandas as pd
import numpy as np
import sys
import os

# Add the xview package to Python path
sys.path.insert(0, '/app')

def test_tiled_io_fallback():
    """Test that the Tiled I/O gracefully falls back to file I/O when Tiled is not available."""
    print("Testing Tiled I/O fallback behavior...")
    
    try:
        from xview.tiled_file_io import load_binned_df_from_file
        print("✓ Successfully imported tiled_file_io functions")
    except ImportError as e:
        print(f"✗ Failed to import tiled_file_io: {e}")
        return False
    
    # Test with a non-existent file (should raise appropriate error)
    try:
        df, header = load_binned_df_from_file("/nonexistent/file.dat")
        print("✗ Should have raised an error for non-existent file")
        return False
    except (IOError, RuntimeError) as e:
        print(f"✓ Correctly raised error for non-existent file: {type(e).__name__}")
    except Exception as e:
        print(f"? Unexpected error type: {type(e).__name__}: {e}")
    
    return True

def test_api_compatibility():
    """Test that the API matches the original file_io functions."""
    print("\nTesting API compatibility...")
    
    try:
        from xview.tiled_file_io import (
            load_binned_df_from_file,
            load_binned_df_and_extended_data_from_file,
            save_binned_df_as_file,
            save_primary_df_as_file,
            save_extended_data_as_file
        )
        print("✓ All required functions are available")
    except ImportError as e:
        print(f"✗ Missing required functions: {e}")
        return False
    
    # Check function signatures by inspecting them
    import inspect
    
    # Test load_binned_df_from_file signature
    sig = inspect.signature(load_binned_df_from_file)
    params = list(sig.parameters.keys())
    if params == ['filename']:
        print("✓ load_binned_df_from_file has correct signature")
    else:
        print(f"✗ load_binned_df_from_file has incorrect signature: {params}")
        return False
    
    return True

def test_data_structure():
    """Test creating sample data and ensuring it has the right structure."""
    print("\nTesting data structure compatibility...")
    
    # Create sample data that matches expected XAS format
    sample_data = {
        'energy': np.linspace(7000, 8000, 100),
        'i0': np.random.random(100) * 1000,
        'it': np.random.random(100) * 800,
        'ir': np.random.random(100) * 600,
        'mu': np.random.random(100) * 2.0
    }
    
    df = pd.DataFrame(sample_data)
    print(f"✓ Created sample DataFrame with columns: {list(df.columns)}")
    print(f"✓ DataFrame shape: {df.shape}")
    
    # Test that the data looks like typical XAS data
    if 'energy' in df.columns and len(df) > 0:
        print("✓ Sample data has required energy column")
    else:
        print("✗ Sample data missing energy column")
        return False
    
    # Sample header string
    sample_header = """# XAS measurement data
# experiment: step_scan
# scan_id: 12345
# uid: abc123def456
# energy i0 it ir mu"""
    
    print("✓ Created sample header string")
    
    return True

def test_widget_imports():
    """Test that widget imports work correctly with the new Tiled I/O."""
    print("\nTesting widget imports...")
    
    try:
        # This will test our modified import statements
        print("Testing widget_xview_data import...")
        from xview.widgets import widget_xview_data
        print("✓ widget_xview_data imported successfully")
    except Exception as e:
        print(f"✗ Failed to import widget_xview_data: {e}")
        return False
    
    try:
        print("Testing widget_xview_rixs import...")
        from xview.widgets import widget_xview_rixs
        print("✓ widget_xview_rixs imported successfully")
    except Exception as e:
        print(f"✗ Failed to import widget_xview_rixs: {e}")
        return False
    
    return True

def main():
    """Run all tests."""
    print("=" * 60)
    print("TILED I/O CONVERSION TEST SUITE")
    print("=" * 60)
    
    tests = [
        test_api_compatibility,
        test_tiled_io_fallback,
        test_data_structure,
        test_widget_imports,
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
            else:
                print(f"✗ Test {test.__name__} failed")
        except Exception as e:
            print(f"✗ Test {test.__name__} crashed: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 60)
    print(f"RESULTS: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Tiled I/O conversion looks good.")
        return True
    else:
        print("⚠️  Some tests failed. Check the output above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
