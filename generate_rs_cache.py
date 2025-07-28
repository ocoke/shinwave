import os, sys
import numpy as np
import pickle

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.fec import create_reed_solomon_generator_matrix, gf_matrix_inverse, init_gf

def main():
    print("Pre-computing Reed-Solomon matrix inverse...")
    
    init_gf()
    
    k, n = 223, 255
    G = create_reed_solomon_generator_matrix(k, n, 256)
    G_sub = G[:k, :]
    matrix_inverse = gf_matrix_inverse(G_sub)
    
    cache_file = os.path.join(project_root, "rs_matrix_inverse_cache.pkl")
    with open(cache_file, 'wb') as f:
        pickle.dump(matrix_inverse, f)
    
    print(f"Matrix inverse saved to {cache_file}")
    print(f"File size: {os.path.getsize(cache_file)} bytes")

if __name__ == "__main__":
    main() 