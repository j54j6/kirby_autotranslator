#This file contains come functions useable for Kirby CMS

import os
import logging
import json 
import requests

#from urllib.parse import urljoin
from posixpath import join as urljoin
from base64 import b64encode
from generics import get_array_data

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

def read_fs_site(path: str):
    if not file_exist(path):
        return False
    
    try:
        with open(path, "r") as file:
            file_data = file.read()
    except:
        logging.error("Error while reading file " + path)
        exit()

    #split the whole file with the default locator ("----")

    spliited_file = file_data.split("----")

    return spliited_file

# Authorization token: we need to base 64 encode it 
# and then decode it to acsii as python 3 stores it as a byte string
def basic_auth(username, password):
    token = b64encode(f"{username}:{password}".encode('utf-8')).decode("ascii")
    return f'Basic {token}'

def send_request(type, target, params=None, headers:dict = None, body:dict|str= None, api_user_needed:bool=False, api_username:str|None = None, api_password:str|None = None):
    if not headers == None:
        req_headers = headers
    else:
        req_headers = {}
    if api_user_needed:
        token = basic_auth(api_username, api_password)
        req_headers['Authorization'] = token
    
    
    if type.lower() == "patch":
        return requests.patch(target, json=body, params=params, headers=req_headers)
    if type.lower() == "post":
        return requests.post(target, json=body, headers=req_headers, params=params)
    else:
        return requests.get(target, headers=req_headers, params=params)
    

#This function is used to fetch the content of the target
def fetch_content(target:str, page_identifier:str, page:int|None = None, limit:int|None = None, select:list|None = None, api_user_needed:bool=False, api_username:str|None = None, api_password:str|None = None):
    request_target = urljoin(target, page_identifier)
    target = urljoin(request_target, "children")

    query:list = {}

    if not limit == None and limit > 0:
        query["limit"] = limit
    if not select == None:
        query["select"] = ','.join(select)
    if not page == None and page > 0:
        query["page"] = page
    
    request = send_request(type="GET", target=target, params=query, api_user_needed=api_user_needed, api_username=api_username, api_password=api_password)
    
    try:
        response = request.json()
        if response["code"] == 200:
            if "data" in response:
                return response["data"]
            else:
                logging.error("No data field in response!")
                logging.error(response)
                return False
        else:
            logging.error("Error while fetching Data! - Http Code not 200 but " + str(response["code"]))
            logging.error(response)
            return False
    except Exception as e:
        logging.error("Error while processing response")
        logging.error(e)
        return False 

def fetch_file_translated(target:str, page_identifier:str, page:int|None = None, lang_access_key:str = None, api_user_needed:bool=False, api_username:str|None = None, api_password:str|None = None):
    request_target = urljoin(target, page_identifier)
    target = urljoin(request_target, "children")
    target = urljoin(target, "search")

    query:list = {}

    query["limit"] = 1 #Only one article should be sent back when using the id
    query["select"] = "content" #Only the content is needed to decide if the file is already translated. All translation data are stored in the default_lang file
    query["q"] = page

    print("Check query: " + page)
    
    request = send_request(type="GET", target=target, params=query, api_user_needed=api_user_needed, api_username=api_username, api_password=api_password)
    
    try:
        response = request.json()
        if response["code"] == 200:
            if "data" in response and "pagination" in response:
                if not response["pagination"]["total"] == 1:
                    logging.warning("The requested ID returns two items! - Please use a more specific ID! - Can't decide if file already translated")
                    return False
                else:
                    result = response["data"][0]["content"][lang_access_key]
                    if not result:
                        #logging.debug("File " + page + " is not translated yet!")
                        return False
                    else:
                        #logging.debug("File " + page + " is already translated!")
                        return True
            else:
                logging.error("No data or pagination field in response!")
                logging.error(response)
                return False
        else:
            logging.error("Error while fetching Data! - Http Code not 200 but " + str(response["code"]))
            logging.error(response)
            return False
    except Exception as e:
        logging.error("Error while processing response")
        logging.error(e)
        return False 

#This function iterates over the whole blueprint and searches for keys with the name "fields". All matching field-locators (path to the key from root) are returned in a list
def find_blueprint_fields(blueprint, field_name="fields"):
    #Iterate over the root
    findings:list = []

    def iterate(blueprint, path=None, list_mode:bool = False):
        if not list_mode:
            for element in blueprint:
                if path == None:
                    follow_path = element
                else:
                    follow_path = path + ":" + element
                if element == field_name:
                    findings.append(follow_path)
                if type(blueprint[element]) == dict:
                    result = iterate(blueprint[element], follow_path)
                elif type(blueprint[element]) == list:
                    result = iterate(blueprint[element], follow_path, True)
        else:
            for element in range(0, len(blueprint)):
                if path == None:
                    follow_path = element
                else:
                    follow_path = path + ":" + str(element)
                if element == field_name:
                    findings.append(follow_path)
                if type(blueprint[element]) == dict:
                    result = iterate(blueprint[element], follow_path)
                elif type(blueprint[element]) == list:
                    result = iterate(blueprint[element], follow_path, True)


    if type(blueprint) == list:
        iterate(blueprint, None, True)
    elif type(blueprint) == dict:
        iterate(blueprint)
    else:
        logging.error("Unexcepted type! - Type: " + str(type(blueprint)))
        return False

    if len(findings) > 0:
        return findings
    else:
        return False

#This function is used to fetch all fields out of an blueprint to work with. The parameter "only_defined_default_value" is used to only return fields that have a default value defined. If false all fields of the blueprint are returned
def get_blueprint_fields(blueprint:list, only_defined_default_value:bool=True):
    field_keys = find_blueprint_fields(blueprint)
    
    fields:list = []

    if type(field_keys) == bool and field_keys == False:
        logging.warning("Can't find any field keys in the given blueprint! - Return False")
        return False
    else:
        for access_key in field_keys:
            access_key_splitted = access_key.split(":")
            extractd_fields = get_array_data(blueprint, access_key_splitted)

            if not only_defined_default_value:
                if not type(extractd_fields) == bool:
                    fields.append(extractd_fields)
                else:
                    logging.warning("Error while extracting fields - Check logs! - Continue")
                    continue
            else:
                default_fields = {}
                for field in extractd_fields:
                    has_default = find_blueprint_fields(extractd_fields[field], "default")
                    if (type(has_default) == list or type(has_default) == dict) and len(has_default) > 0:
                        default_fields[field] = extractd_fields[field]
                fields.append(default_fields)
    return fields

#This function get the total amount of content that needs to be processed
def fetch_total_number_of_content(target:str, page_identifier:str, api_user_needed: bool = False, api_username: str | None = None, api_password: str | None = None):
    request_target = urljoin(target, page_identifier)
    target = urljoin(request_target, "children")
    
    logging.debug("Target: " + target)
    query = {"limit": "1", "select": ""}
    request = send_request(type="GET", target=target, params=query, api_user_needed=api_user_needed, api_username=api_username, api_password=api_password)

    try:
        response = request.json()
        if response["code"] == 200:
            if "pagination" in response and "total" in response["pagination"]:
                return response["pagination"]["total"]
            else:
                logging.error("Received unexcepted response!")
                logging.error("Response: " + response)
                return False
        else:
            logging.error("Error while fetching Data! - Http Code not 200 but " + str(response["code"]))
            logging.error(response)
            return False
    except Exception as e:
        logging.error("Error while processing response")
        logging.error(e)
        return False
    
#This function is used to return all keys availiable in a dict
def get_content_fields(data):
    fields=[]
    for key in data:
        fields.append(key)
    
    return fields

#This function is used to update an existing page using the page id provided by the kirby api. 
#This function cn be used to translate a given page for example
def post_content(target, page_identifier, children_id, data:dict, headers:dict = None, api_user_needed:bool=False, api_username:str|None = None, api_password:str|None = None):
    endpoint_identifier = page_identifier + "+" + children_id
    request_target = request_target = urljoin(target, endpoint_identifier)

    request = send_request(type="PATCH", body=data, target=request_target, headers=headers, api_user_needed=api_user_needed, api_username=api_username, api_password=api_password)
    
    try:
        response = request.json()
        if response["code"] == 200:
            if "data" in response:
                return True
            else:
                logging.error("No data field in response!")
                logging.error(response)
                return False
        else:
            logging.error("Error while posting Data! - Http Code not 200 but " + str(response["code"]))
            logging.error(response)
            return False
    except Exception as e:
        logging.error("Error while processing response")
        logging.error(e)
        return False 

def set_as_translated(target, page_identifier, children_id, translated_access_key:str = None, translated:bool = True, api_user_needed:bool=False, api_username:str|None = None, api_password:str|None = None):
    endpoint_identifier = page_identifier + "+" + children_id
    request_target = request_target = urljoin(target, endpoint_identifier)

    print(request_target)
    request = send_request(type="PATCH", body={translated_access_key: translated}, target=request_target, api_user_needed=api_user_needed, api_username=api_username, api_password=api_password)
    
    try:
        response = request.json()
        if response["code"] == 200:
            if "data" in response:
                return True
            else:
                logging.error("No data field in response!")
                logging.error(response)
                return False
        else:
            logging.error("Error while posting Data! - Http Code not 200 but " + str(response["code"]))
            logging.error(response)
            return False
    except Exception as e:
        logging.error("Error while processing response")
        logging.error(e)
        return False 