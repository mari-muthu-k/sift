from log import logger

def read_file(file_path)->str:
    contents = ""
    try:
        with open(file_path, 'r',encoding="utf-8") as file:
            contents = file.read()
    except UnicodeDecodeError:
        logger.warning("UTF-8 decoding failed, trying latin1.")
        with open(file_path, 'r', encoding="latin1") as f:
            contents = f.read()
    except (FileNotFoundError, IOError) as e:
        logger.error(f"Error reading file {file_path}: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error reading file {file_path}: {str(e)}")
        raise
    return contents