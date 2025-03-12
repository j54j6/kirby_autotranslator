import argparse
import logging
import sys
import os
import json 
import math

#from urllib.parse import urljoin
from posixpath import join as urljoin
from base64 import b64encode
from requests import Request, Session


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

#This function is used to fetch the content of the target
def fetch_content(target:str, page_identifier:str, page:int|None = None, limit:int|None = None, select:list|None = None):
    request_target = urljoin(target, page_identifier)
    target = urljoin(request_target, "children")

    query:list = {}

    if not limit == None and limit > 0:
        query["limit"] = limit
    if not select == None:
        query["select"] = ','.join(select)
    if not page == None and page > 0:
        query["page"] = page
    
    request = send_request("GET", target, params=query)
    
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

# Authorization token: we need to base 64 encode it 
# and then decode it to acsii as python 3 stores it as a byte string
def basic_auth(username, password):
    token = b64encode(f"{username}:{password}".encode('utf-8')).decode("ascii")
    return f'Basic {token}'

def send_request(type, target, params):
    session = Session()
    
    request = Request(type, target, params=params)
    prepare_request = session.prepare_request(request)

    if config["api_user_needed"]:
        token = basic_auth(config["api_username"], config["api_password"])
        prepare_request.headers['Authorization'] = token
    
    return session.send(prepare_request)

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


def get_check_for_field_default_value(field):
    return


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

#This function is used to return all keys availiable in a dict
def get_content_fields(data):
    fields=[]
    for key in data:
        fields.append(key)
    
    return fields

#This function is used to process one given content element and check it for all needed keys as well as modifying it if needed
def translate_element(element:list):
    try:
        #All selecteed data should be in the given element - extract them all in single variables and check if there are existing
        blueprint = None
        content = None
        publishing_state = None
        title = None
        id = None

        if "blueprint" in element:
            blueprint = element["blueprint"]
        else:
            logging.warning("Key \"blueprint\" does not exist in the given element!")
        if "content" in element:
            content = element["content"]
        else:
            logging.warning("Key \"content\" does not exist in the given element!")
        if "status" in element:
            publishing_state = element["status"]
        else:
            logging.warning("Key \"status\" does not exist in the given element!")
        if "title" in element:
            title = element["title"]
        else:
            logging.warning("Key \"title\" does not exist in the given element!")
        if "id" in element:
            id = element["id"]
        else:
            logging.warning("Key \"id\" does not exist in the given element!")

    except Exception as e:
        logging.error("Error while processing Element!")
        logging.error(e)
        exit()
    
    #Fetch all expected fields from the blueprint. All fields are delivered as a list of dicts[{}, {}]
    expected_fields = get_blueprint_fields(blueprint)
    #Fetch all existing fields of the content. All fields are delivered as a list.
    existing_fields = get_content_fields(content)

    missing_fields:list = []
    for expected_field_set in expected_fields:
        for expected_field in expected_field_set:
            print("Is " + str(expected_field) + " in existing fields")
            if not expected_field in existing_fields:
                missing_fields.append(expected_field)
    
    print("Title: " + title)
    print("Missing:")
    print(missing_fields)
    print("Existing")
    print(existing_fields)
    exit()

#This function get the total amount of content that needs to be processed
def fetch_total_number_of_content(target:str, page_identifier:str):
    request_target = urljoin(target, page_identifier)
    target = urljoin(request_target, "children")
    
    logging.debug("Target: " + target)
    query = {"limit": "1", "select": ""}
    request = send_request("GET", target, params=query)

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

#MAIN
parser=argparse.ArgumentParser(
    prog="Kirby3-Blueprint-Check",
    description="This program is used to automatically update content and sync it with its own blueprint"
)
parser.add_argument("-config", help="Config File with all domains and targets (default=./config.json)", default="./config.json", required=False)

args=parser.parse_args()

#set logger and configure it
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s %(levelname)-8s %(message)s', datefmt='%a, %d %b %Y %H:%M:%S', filename='./test.log', filemode='a')
logging.getLogger().addHandler(logging.StreamHandler(sys.stdout))

#Check if config File exist and is valid JSON
config = load_config(args.config)

#Check if config is successfully loaded
if not config:
    logging.error("Stop Script - Error while loading config!")
    exit(-1)

#check if all mandatory keys needed are in the config
if not "target" in config or not "page" in config or not "endpoint" in config or not "api_user_needed" in config or not "api_username" in config or not "api_password" in config :
    logging.error("Missing key in config file! - Please read the manual!")
    exit(-1)

logging.info("Start fetching content...")

api_endpoint = urljoin(config["target"], config["endpoint"])

content_num:int|bool = fetch_total_number_of_content(api_endpoint, config["page"])

if content_num == False and type(content_num) == bool:
    logging.error("Error while fetching number of content entries!")
    exit()

if content_num == 0 and type(content_num) == int:
    logging.info("No content found for the given target! - Sucess")
    exit()

logging.info("Found " + str(content_num) + " entries.")

limit_execution:int|None = config["limit"]


#If limiter is enabled iterate over pages and modify content as needed
if not limit_execution == None:
    logging.info("Limiter enabled - Configured Limit: " + str(limit_execution))
    pages_avail = math.ceil(content_num/limit_execution)
    logger.debug("Availiable pages: " + str(pages_avail))

    for current_page in range(1, pages_avail+1):
        logger.debug("Fetch content from page " + str(current_page))
        #contains all page data needed for further processing
        page_content = fetch_content(target=api_endpoint, page_identifier=config["page"], page=current_page, limit=limit_execution, select={"id", "title", "content", "status", "blueprint"})

        if page_content == False:
            logging.error("Error while fetching content from page " + str(current_page) + " - SKIP page")
            continue

        for element in page_content:
            processed_element = process_element(element)

