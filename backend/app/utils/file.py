def read_file(file_path)->str:
    contents = ""
    try:
        with open(file_path, 'r',encoding="utf-8") as file:
         contents = file.read()
    except UnicodeDecodeError:
        print("UTF-8 decoding failed, trying latin1.")
        with open(file_path, 'r', encoding="latin1") as f:
            contents = f.read()
    except (FileNotFoundError, IOError) as e:
        raise Exception(f"Error reading file {file_path}: {str(e)}")
    except Exception as e:
        raise Exception(f"Unexpected error reading file {file_path}: {str(e)}")
    return contents