"""Tiled-based I/O that matches the file_io API for seamless conversion."""

import pandas as pd
import numpy as np
from typing import Tuple, Dict, Any, Optional
from pathlib import Path
import json

try:
    from tiled.client import from_uri, from_profile
    from tiled.client.node import Node
    from tiled.queries import Key
    from tiled.client.cache import Cache
except ImportError:
    print("Warning: Tiled not available. File-based I/O will be used.")
    Node = None


class TiledFileIO:
    """Tiled client wrapper that provides file_io compatible API."""
    
    def __init__(self, tiled_node: Optional[Node] = None, base_path: str = "/data"):
        self.tiled_node = tiled_node
        self.base_path = base_path
        self._ensure_connection()
    
    def _ensure_connection(self):
        """Ensure we have a valid tiled connection."""
        if self.tiled_node is None and Node is not None:
            try:
                # Try to connect to ISS Tiled server
                tiled_catalog = from_profile('nsls2', cache=Cache.in_memory(2e9))
                self.tiled_node = tiled_catalog["iss"]["processed"]  # Use processed data node
            except Exception as e:
                print(f"Warning: Could not connect to Tiled server: {e}")
                self.tiled_node = None
    
    def _path_to_key(self, filepath: str) -> str:
        """Convert file path to Tiled key."""
        # Convert file path to a key that can be used in Tiled
        # Remove file extension and normalize path
        path = Path(filepath)
        # Use the stem (filename without extension) as the key
        # This assumes scan data is keyed by scan name/uid
        return path.stem
    
    def _key_to_path(self, key: str) -> str:
        """Convert Tiled key back to file path format."""
        # For compatibility, reconstruct a path-like string
        return f"{self.base_path}/{key}.dat"
    
    def load_binned_df_from_file(self, filename: str) -> Tuple[pd.DataFrame, str]:
        """Load binned data from Tiled, maintaining file_io API compatibility.
        
        Args:
            filename: File path (will be converted to Tiled key)
            
        Returns:
            Tuple of (DataFrame, header_string) matching file_io API
        """
        if self.tiled_node is None:
            raise RuntimeError("Tiled connection not available")
        
        key = self._path_to_key(filename)
        
        try:
            # Try to get data from Tiled
            data_node = self.tiled_node[key]
            
            # Read the main data (should be a DataFrame or structured array)
            df = data_node.read()
            
            # Get metadata to reconstruct header
            metadata = data_node.metadata
            header = self._metadata_to_header(metadata)
            
            # Ensure energy column handling (matches file_io behavior)
            energy_key = None
            for col in df.columns:
                if 'energy' in col.lower():
                    energy_key = col
                    break
            
            if energy_key and energy_key != 'energy':
                df = df.rename(columns={energy_key: 'energy'})
                df = df.sort_values('energy')
            
            return df, header
            
        except KeyError:
            raise IOError(f'The data with key {key} (from {filename}) does not exist in Tiled.')
    
    def load_binned_df_and_extended_data_from_file(self, filename: str, 
                                                   ext_data_path: str = 'extended_data') -> Tuple[pd.DataFrame, Dict, str]:
        """Load binned data and extended data from Tiled.
        
        Args:
            filename: File path (will be converted to Tiled key)
            ext_data_path: Extended data path (used as sub-key)
            
        Returns:
            Tuple of (DataFrame, extended_data_dict, header_string)
        """
        # Get main data
        df, header = self.load_binned_df_from_file(filename)
        
        # Try to get extended data
        key = self._path_to_key(filename)
        extended_data = {}
        
        try:
            ext_node = self.tiled_node[key][ext_data_path]
            # Read all extended data entries
            for ext_key in ext_node.keys():
                extended_data[ext_key] = ext_node[ext_key].read()
        except KeyError:
            # No extended data available
            pass
        
        return df, extended_data, header
    
    def save_binned_df_as_file(self, path_to_file: str, df: pd.DataFrame, comments: str):
        """Save binned DataFrame to Tiled.
        
        Args:
            path_to_file: File path (will be converted to Tiled key)
            df: DataFrame to save
            comments: Header comments to save as metadata
        """
        if self.tiled_node is None:
            raise RuntimeError("Tiled connection not available")
        
        key = self._path_to_key(path_to_file)
        
        # Parse comments to extract metadata
        metadata = self._header_to_metadata(comments)
        metadata['original_filename'] = path_to_file
        metadata['data_type'] = 'binned'
        
        # Save DataFrame to Tiled
        try:
            # Check if node has write capabilities
            if hasattr(self.tiled_node, 'write_dataframe'):
                self.tiled_node.write_dataframe(df, key=key, metadata=metadata)
            else:
                # Fallback: convert to structured array if write_dataframe not available
                self.tiled_node.write_array(df.to_records(index=False), key=key, metadata=metadata)
        except Exception as e:
            print(f"Warning: Could not save to Tiled: {e}. Data not persisted.")
    
    def save_extended_data_as_file(self, path_to_file: str, extended_data: Dict[str, Any], 
                                   data_kind: str = 'default', ext_data_path: str = 'extended_data',
                                   metadata_dict: Optional[Dict] = None):
        """Save extended data to Tiled.
        
        Args:
            path_to_file: File path (will be converted to Tiled key)
            extended_data: Dictionary of extended data to save
            data_kind: Type of data being saved
            ext_data_path: Extended data path (used as sub-key)
            metadata_dict: Additional metadata
        """
        if self.tiled_node is None or not extended_data:
            return
        
        key = self._path_to_key(path_to_file)
        
        try:
            # Create or get extended data sub-node
            if hasattr(self.tiled_node, 'create_container'):
                ext_node = self.tiled_node.create_container(f"{key}/{ext_data_path}")
            else:
                # Fallback approach
                ext_node = self.tiled_node
                key = f"{key}/{ext_data_path}"
            
            # Save each extended data item
            for ext_key, ext_value in extended_data.items():
                ext_metadata = {'data_kind': data_kind, 'parent_scan': key}
                if metadata_dict:
                    ext_metadata.update(metadata_dict)
                
                # Convert to numpy array if needed
                if isinstance(ext_value, list):
                    ext_value = np.array(ext_value)
                
                if hasattr(ext_node, 'write_array'):
                    ext_node.write_array(ext_value, key=ext_key, metadata=ext_metadata)
                    
        except Exception as e:
            print(f"Warning: Could not save extended data to Tiled: {e}")
    
    def _metadata_to_header(self, metadata: Dict) -> str:
        """Convert Tiled metadata back to header string format."""
        header_lines = []
        
        # Add standard header comment
        header_lines.append("# XAS data processed and stored via Tiled")
        
        # Add key metadata as comments
        for key, value in metadata.items():
            if key.startswith('_') or key in ['structure_family', 'structure']:
                continue  # Skip internal Tiled metadata
            header_lines.append(f"# {key}: {value}")
        
        return '\n'.join(header_lines)
    
    def _header_to_metadata(self, header: str) -> Dict:
        """Parse header string to extract metadata."""
        metadata = {}
        
        for line in header.split('\n'):
            line = line.strip()
            if line.startswith('#') and ':' in line:
                # Parse key: value pairs
                line = line[1:].strip()  # Remove #
                if ':' in line:
                    key, value = line.split(':', 1)
                    metadata[key.strip()] = value.strip()
        
        return metadata


# Global instance for easy access
_tiled_io = None

def get_tiled_io() -> TiledFileIO:
    """Get the global TiledFileIO instance."""
    global _tiled_io
    if _tiled_io is None:
        _tiled_io = TiledFileIO()
    return _tiled_io


# API-compatible functions that match xas.file_io signatures
def load_binned_df_from_file(filename: str) -> Tuple[pd.DataFrame, str]:
    """Load binned data from Tiled with file_io API compatibility."""
    return get_tiled_io().load_binned_df_from_file(filename)


def load_binned_df_and_extended_data_from_file(filename: str, 
                                               ext_data_path: str = 'extended_data') -> Tuple[pd.DataFrame, Dict, str]:
    """Load binned data and extended data from Tiled with file_io API compatibility."""
    return get_tiled_io().load_binned_df_and_extended_data_from_file(filename, ext_data_path)


def save_binned_df_as_file(path_to_file: str, df: pd.DataFrame, comments: str):
    """Save binned DataFrame to Tiled with file_io API compatibility."""
    return get_tiled_io().save_binned_df_as_file(path_to_file, df, comments)


def save_primary_df_as_file(path_to_file: str, df: pd.DataFrame, comments: str):
    """Alias for save_binned_df_as_file to match file_io API."""
    return save_binned_df_as_file(path_to_file, df, comments)


def save_extended_data_as_file(path_to_file: str, extended_data: Dict[str, Any], 
                               data_kind: str = 'default', ext_data_path: str = 'extended_data',
                               metadata_dict: Optional[Dict] = None):
    """Save extended data to Tiled with file_io API compatibility."""
    return get_tiled_io().save_extended_data_as_file(path_to_file, extended_data, data_kind, ext_data_path, metadata_dict)
