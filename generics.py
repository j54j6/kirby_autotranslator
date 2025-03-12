import os
import logging
import json

#Check if a given file exist - if not return false
def file_exist(path):
    if(path is None):
        logging.warn("No path  provided!")
        return False
    else:
        path_exist = os.path.exists(path)
        path_is_file = os.path.isfile(path)

        if(path_exist and path_is_file):
            return True
        else:
            return False
        
#load the config from a given path and return the JSON file as dict
def load_config(path):
    if(not file_exist(path)):
        logging.error("The given path " + path + " does not exist! - Please provide a valid config path")
        return False
    else:
        try:
            config_file = open(path)
            config_data = json.load(config_file)
            config_file.close()

            if(not config_data == False):
                logging.debug("Config successfully loaded")
                return config_data
            else:
                logging.error("Error while loading the config!")
                return False
        except:
            logging.error("Error while loading the config!")

#returns data of an array or list with a given path provided as list
def get_array_data(data:list|dict, path:list):
    try:
        data_array = data
        for selector in path:
            if type(data_array) == list:
                data_array = data_array[int(selector)]
            else:
                data_array = data_array[selector]
        return data_array
    except Exception as e:
        logging.error("Error while accessing array! - return null")
        logging.error(e)
        return []
    
#set a specific value in an array to a defined value
def set_array_data(source_array:list|dict, key:str|None = None, value=None, path:list = None):
    try:
        data_array = source_array
        for selector in path:
            if type(data_array) == list:
                data_array = data_array[int(selector)]
            else:
                data_array = data_array[selector]
        
    except Exception as e:
        logging.error("Error while accessing array and modify data! - return null")
        logging.error(e)
        return []

#This function is used to return all keys availiable in a dict
def get_content_fields(data):
    fields=[]
    for key in data:
        fields.append(key)
    
    return fields

