import re

def normalize_to_stream(input_str: str) -> str:
    """
    Converts a LeetCode input string into a flat, length-prepended data stream.
    
    Example Input:  "nums = [2, 7], target = 9"
    Example Output: "2 2 7 9" 
    (Explanation: '2' is length of array, '2 7' are elements, '9' is target)
    """
    try:
        # 1. Parse string to Python Dict using the existing trick
        # "nums=[2,7], target=9" -> {'nums': [2, 7], 'target': 9}
        input_dict = eval(f"dict({input_str})")
        
        stream_parts = []
        
        # 2. Iterate through values (Order is preserved in Python 3.7+)
        for val in input_dict.values():
            flatten_value(val, stream_parts)
            
        # 3. Join with spaces
        return " ".join(stream_parts)
        
    except Exception as e:
        print(f"Normalization Error for input '{input_str}': {e}")
        return ""

def flatten_value(val, out_list):
    """
    Recursively flattens Python objects into a stream list.
    """
    if val is None:
        return 
        
    if isinstance(val, bool):
        # Convert True -> "true", False -> "false" 
        # (Standard C++ cin >> bool handles "1"/"0" or "true"/"false" via boolalpha)
        # We'll use 1/0 for maximum compatibility with C-style int logic too.
        out_list.append("1" if val else "0")
        
    elif isinstance(val, str):
        # CRITICAL FIX: Wrap strings in quotes.
        # This allows C++ std::quoted() to read "hello world" as one variable.
        out_list.append(f'"{val}"')
        
    elif isinstance(val, list):
        # Recursion: Size first, then Data
        out_list.append(str(len(val)))
        for item in val:
            flatten_value(item, out_list)
            
    else:
        # Numbers
        out_list.append(str(val))

# --- TEST BLOCK (You can run this file directly to check) ---
if __name__ == "__main__":
    # Test 1: Standard Array + Int
    inp1 = "nums = [2, 7], target = 9"
    print(f"Input: {inp1}\nStream: {normalize_to_stream(inp1)}\n")
    
    # Test 2: Nested Arrays (Matrix)
    inp2 = "grid = [[1, 2], [3, 4]]"
    print(f"Input: {inp2}\nStream: {normalize_to_stream(inp2)}\n")
    
    # Test 3: Large Numbers
    inp3 = "val = 10000000000"
    print(f"Input: {inp3}\nStream: {normalize_to_stream(inp3)}")