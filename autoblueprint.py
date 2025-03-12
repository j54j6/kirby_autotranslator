#!/usr/bin/env python
import json
import os
import yaml
import logging
import sys

from generics import file_exist, get_array_data
from pathlib import Path
from kirby import read_site

#This Script is used to update all files using the specified blueprint and add / delete fields that are saved in files based on the blueprint

blueprint_folder = "\\\\kirby-test.jr.local\kirby-test\site\\blueprints"
blueprint_list = [
    {
        "type": "pages", 
        "name": "article.yml", 
        "target_dir": "\\\\kirby-test\\kirby-test\\content\\1_blog",
        "filename": [
            "article*",
            "blog*"
        ],
        "ignore_files": [
            "blog.de.txt",
            "blog.en.txt"
        ],
        "allowed_files_filter_active": True,
        "allowed_files": [
            "article.de.txt",
            "article.en.txt"
        ],
        "valid_extensions": [
            "txt"
        ],
        "fields_target": [
            "tabs:content:columns:main:fields",
            "tabs:content:columns:sidebar:sections:meta:fields"
        ]
    }
]


logger = logging.getLogger("stdOut")
logger.setLevel(logging.DEBUG)


formatter = logging.Formatter("%(name)s - %(levelname)s - %(message)s")
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

def check_file(file: Path, fields: list):
    if not os.path.exists(file):
        return False
    else:
        #Check if there are all fields in the given file
        logging.debug("Checking file ")

#This function is used to modify the given file based on a key definition list
def modify_file(file:Path, missing_keys:list, key_definition:list):
    logger.info("Modify file " + file)
    for field in key_definition:
        name_of_key:str = list(field.keys())[0]

        if name_of_key in missing_keys:
            name_of_key_in_file = name_of_key.capitalize()
            value = field[name_of_key]["default"]

            print("---")
            print(name_of_key)
            print(value)

    exit()

#This function is used to check a given file string against a defined set of keys needed in this file. 
# This function extracts all keys defined in the given content_string and tries to macht these. The comparison is NOT case-sensitive!   
#Input 
#   Content_string: 
#       List with all extracted Keys of the original File (e.g: ['Title', 'Post-content', 'Overview', 'Pinned', 'Date', 'Author', 'Tags', 'Article-cover', 'En-translated', 'Translation-enable', 'Meta-description', 'Meta-title', 'Meta-canonical-url', 'Sitemap-changefreq', 'Og-title', 'Og-description', 'Og-image', 'Robots-index', 'Robots-follow', 'Robots-archive', 'Robots-imageindex', 'Robots-snippet', 'Jsonld', 'Picture', 'Uuid'])
#   fields_array:
#       List with all excepted keys needed in the file to function properly (e.g: [{'post_content': {'type': 'blocks', 'size': 'large', 'default': None, 'required': True, 'label': {'de': 'Artikel Text', 'en': 'Article Text'}}}, {'overview': {'default': '', 'type': 'textarea', 'size': 'small', 'label': {'de': 'Zusammenfassung', 'en': 'Overview'}}}, {'pinned': {'type': 'toggle', 'default': False, 'label': {'en': 'Pin this article?', 'de': 'Diesen Artikel anpinnen?'}, 'text': ['Not Pinned', 'Pinned']}}, {'date': {'type': 'date', 'time': True, 'default': 'now', 'label': {'de': 'Verfassungsdatum', 'en': 'Date'}}}, {'en_translated': {'type': 'toggle', 'default': False, 'label': 'English Translated', 'text': ['no', 'yes']}}, {'translation_enable': {'type': 'toggle', 'default': True, 'label': 'Enable translation', 'text': ['no', 'yes']}}])
#
def check_file_data(content_string:list, fields_array: list):
    existing_keys = list()
    for field in content_string:
        field= field.lower()
        existing_keys.append(field)
    expected_keys = list()
    for field in fields_array:
        name_of_key:str = list(field.keys())[0]
        name_of_key = name_of_key.lower()
        expected_keys.append(name_of_key)

    not_existing_keys = list()
    for check_key in expected_keys:
        if not check_key in existing_keys:
            not_existing_keys.append(check_key)
        
    if len(not_existing_keys) == 0:
        return {
            "missing_keys": None,
            "valid": True
        }
    else:
        return {
            "missing_keys": not_existing_keys,
            "valid": False
        }
        

def iterate_over_target(folder_path: str|Path):
    logger.debug("Checking folder " + folder_path)
    if not os.path.exists(folder_path):
        logger.warning("Given path " + folder_path + " does not exist!")
        return False
    else:
        for file in os.listdir(folder_path):
            file_extension = file.split( ".")
            file_extension.reverse()
            
            if file in blueprint_task["ignore_files"]:
                logging.info("File " + file + " is in the ignore list!")
                continue

            if os.path.isfile(os.path.join(folder_path, file)):
                #Start check if there are all needed fields in file
                try:
                    if not file_extension[0] in blueprint_task["valid_extensions"]:
                        logger.debug("Skip file " + file + " - Unvalid extension")
                        continue
                    if blueprint_task["allowed_files_filter_active"]:
                        if not file in blueprint_task["allowed_files"]:
                            logger.debug("Skip file " + file + " - Not in whitelist")
                            continue
                    with open(os.path.join(folder_path, file), "r", encoding='utf-8') as file_stream:
                        logger.debug("File: " + file)
                        file_content = file_stream.read()
                    #file_content = file_content.replace("\n\n----\n", "----")
                    file_content = file_content.split("----")
                    file_content_modified = list()
                    for value in file_content:
                        #remove all uneeded line breaks from the start of the field
                        file_content_modified_cached = value.lstrip("\n\n") 
                        #remove all uneeded line breaks from the end of the field
                        file_content_modified_cached = file_content_modified_cached.rstrip("\n\n")
                        #Only save the name of the current field in the new list
                        file_content_modified_cached = file_content_modified_cached.split(":")[0]
                        file_content_modified.append(file_content_modified_cached)

                    file_content_checks = check_file_data(file_content_modified, filtered_fields)

                    if not file_content_checks["valid"]:
                        logger.info("INVALID: File " + os.path.join(folder_path, file) + " is not valid!")
                        logger.info("Add following keys: " + str(file_content_checks["missing_keys"]))
                        file_modified = modify_file(os.path.join(folder_path, file), file_content_checks["missing_keys"], filtered_fields)
                    else:
                        logger.debug("VALID: File " + os.path.join(folder_path, file) + " is valid!")
                        continue
                    exit()

                except Exception as error:
                    logging.error("Error whoile reading file " + str(file) + "- Error: " + error)
                    exit()
            else:
                #access the folder and iterate over it
                iterate_over_target(os.path.join(folder_path, file + "/"))




logger.info("Start")
#Check if folder exist to get blueprint

if not Path(blueprint_folder).is_dir():
    logger.error("Blueprint folder does not exist!")
    exit(0)

#iterate over blueprints and update all files

for blueprint_task in blueprint_list:
    #Check if the blueprint task is in correct format
    if not type(blueprint_task) == dict:
        logging.warning("Current blueprint task is not a dict! - SKIP")
        logging.warning("Value: " + blueprint_task)
        continue
    
    #check if all needed keys exist
    if not "type" in blueprint_task or not "name" in blueprint_task or not "target_dir" in blueprint_task or not "fields_target" in blueprint_task:
        logging.warning("One ore more keys are missing! - Needed keys for every task: 'type', 'name', 'target_dir'!")
        logging.warning("Value: " + blueprint_task)
        continue

    #Open the specified blueprint (current task) and apply all needed work
    blueprint_path = Path(blueprint_folder).joinpath(blueprint_task["type"]).joinpath(blueprint_task["name"])

    with open(blueprint_path, "r") as stream:
        try:
            task_data = yaml.safe_load(stream)
        except yaml.YAMLError as exc:
            logging.error("Error while loading blueprint!")
            continue
    
    
    #This array inherits all fields including the default values needed in each document
    blueprint_fields = []
    #iterate over all defined field targets
    for targets in blueprint_task["fields_target"]:
        #Split to get to the fields
        fields_path = targets.split(":")
        data = get_array_data(task_data, fields_path)

        blueprint_fields.append(data)

    #filter all needed fields for files
    #Iterate over all blueprint fields - All fields including a default value will be extracted and used to modify existing files

    filtered_fields = []

    try:
        #iterate over all data and access data to check for default value
        for field_collection in blueprint_fields:
            #access each dict with the key in field_name
            for field_name in field_collection:
                data = field_collection[field_name]
                if "default" in data:
                    filtered_fields.append({field_name:data})
    except Exception as e:
        logging.error("Error while filtering blueprint values!")
        exit()
    
    #open tartget folder and iterate over all files
    target_dir:str = blueprint_task["target_dir"]

    #Iterate through folder
    result = iterate_over_target(target_dir)

    
    


