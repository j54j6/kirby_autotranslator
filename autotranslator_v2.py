#This program is used to automatically translate all content on a kirby cms to defined languages using libreTranslate

import argparse
import logging
import sys
import os
import json 
import math
import requests

from generics import load_config, get_array_data
from posixpath import join as urljoin
from kirby import fetch_total_number_of_content, fetch_content, get_blueprint_fields, get_content_fields, post_content, fetch_file_translated, set_as_translated
from bs4 import BeautifulSoup
from urllib import request, parse

#This function is used to call the translation API - 
def get_call_translation_api(data, target_lang, source_lang="de", translation_type:str = "text"):
    try:
        if data == "" or len(data) < 2:
            logging.debug("Input len < 2 -> return original input")
            return data
        
        url = config["translator_api"]["target_url"]
        
        
        url = urljoin(url, "translate")

        params = {"q": data, "source": source_lang, "target": target_lang, "format": translation_type}

        url_params = parse.urlencode(params)
        req = request.Request(url, data=url_params.encode())
        response = request.urlopen(req)
        response_str = response.read().decode()
        return json.loads(response_str)["translatedText"]
    except Exception as e:
        print(e)
        exit()

#This function is used to return a rule based on the provided page name
def get_rule(page_name, rules:list):
    if not page_name:
        return False
    else:
        for rule in rules:
            if "page_name" in rule and page_name == rule["page_name"]:
                return rule
        return False

def process_html(data, lang):
    
    if isinstance(data, str):
        test = BeautifulSoup(data, "html.parser").findAll()
        [s for s in test.strings]
        exit()

        logging.debug("\n\n --------- SPLIT HTML")
        raw_text = BeautifulSoup(data, "html.parser").get_text()
        logging.debug("\n RAW Text:")
        logging.debug(raw_text)
        raw_text_counter = 0
        record = False
        record_len = {"start": 0, "end": 0}
        to_translate = []
        cache_text = ""

        #iterate over the
        for counter, pointer in enumerate(data):
            if raw_text_counter == len(raw_text):
                break
            if pointer == raw_text[raw_text_counter]:
                if not record:
                    record = True
                    record_len["start"] = counter
                if record:
                    cache_text = cache_text + pointer
                    raw_text_counter+=1
            else:
                if record:
                    record = False
                    record_len["end"] = counter-1
                    to_translate.append({"content": str(cache_text), "start": record_len["start"], "end": record_len["end"]})
                    record_len = {"start": 0, "end": 0}
                    cache_text = ""
        
        record_len["end"] = counter
        to_translate.append({"content": str(cache_text), "start": record_len["start"], "end": record_len["end"]})
        record_len = {"start": 0, "end": 0}
        cache_text = ""
        
        translated_results = translate_html(to_translate, lang)
        #Rebuilt the whole stuff insert the stuff again
        rebuilt_text = ""
        current_end = 0
        try:
            for part, text_part in enumerate(translated_results):
                print(f"\nCurrent Part: {text_part}\n")
                if part == 0:
                    if text_part["start"] != 0:
                        rebuilt_text = data[0:text_part["start"]]
                    rebuilt_text += text_part["content"]
                    current_end = text_part["end"]
                if current_end < text_part["start"]:
                    rebuilt_text += data[current_end:text_part["start"]]
                    rebuilt_text += text_part["content"]
                    current_end = text_part["end"]
                else:
                    rebuilt_text += text_part["content"]
                    current_end = text_part["end"]
                
        except Exception as e:
            logging.error(f"Error while rebuilding message string - Error: {e}")
        return rebuilt_text      
            
    else:
        logging.error("Cant process HTML string - provided data is not a string!")
        return data

def translate_data(data, lang_name = "en"):
    if not data:
        return False
    else:
        try:
            #check if given input contains HTML code. If not just translate the plain input - else insert all content into arrays and replace it after translation
            if not BeautifulSoup(data, "html.parser").find():
                logging.debug("Provided data is no HTML - Translate the text as RAW")
                translated_text = get_call_translation_api(data, lang_name)

                if translated_text:
                    return translated_text
                else:
                    logging.error("Error while translating Text - See Log!")
                    return data
            else:
                #translate using html scan
                translated_html = process_html(data, lang_name)
                return translated_html
        except Exception as e:
            logging.error(f"Error while processing data for translation! - Error: {e}")

def get_is_filter_matching(sub_content, filter_array):
    try:
        #check if the provided filter array is an array
        if(isinstance(filter_array, list)):
            #iterate over all filter values - all of these need to match
            filter_match = True
            for filter_item in filter_array:
                #check if all needed keys are in the filter definition
                if "key" in filter_item and "value" in filter_item:
                    #check if the provided filter matches (check for key)
                    if(filter_item["key"] in sub_content):
                        #Key is existing check for correct content
                        if(sub_content[filter_item["key"]] != filter_item["value"]):
                            filter_match = False
                else:
                    logging.warning("At least one Filter cant be applied due to missing keys!")
                    continue
            if(filter_match):
                #Filter matched
                return True
            else:
                #Filter does not match
                return False
        else:
            logging.error("Unsupported filter definition! - Provide a JSON Array")
    except Exception as e:
        logging.error("Error while trying to check value filter -  Error: " + str(e))
        return False

def get_field_rule(field, rules:list):
    if type(field) == dict:
        for rule in rules:
            if len(rules) == 1:
                if not "filter" in rule:
                    return rule
            if "filter" in rule:
                for filter in rule["filter"]:
                    if filter["key"] in field and filter["value"] == field[filter["key"]]:
                        return rule
        logging.info("[dict] No rule found for field type " + str(field["type"]))
        return False
    if type(field) == str:
        for rule in rules:
            if len(rules) == 1:
                if not "filter" in rule:
                    return rule
                else:
                    logging.error("Currently there are no string filter supported!")
                    exit()
            else:
                logging.error("Currently there are no string filter supported - Please specify your rules!")
                exit()   
        logging.info("[Str] No rule found for field type " + str(field["type"]))
        return False            
    else:
        logging.error("Unexcepted input type - Type: " + str(type(field)))
        logging.debug("Value: ")
        logging.debug(field)
        return False

#This function is used to process all fields and process the field and return the new value that the field needs
#If the field does not match with any rule field than the original input is returned
def get_process_field(content_part_key, content_part_value, rule_fields, target_lang, source_lang="de"):
    #Find all needed fields from the rules
    translation_type = "text"
    applying_field_rules = []

    for rule in rule_fields["fields"]:
        if rule["field_name"] == content_part_key:
            applying_field_rules.append(rule)
    
    if len(applying_field_rules) == 0:
        logging.warning("No rules found for field with name " + content_part_key)
        return content_part_value
    
    #iterate over the given field (e.g. post_content) and try to translate all stuff

    if type(content_part_value) == list:
        result = []
        for field in content_part_value:
            if type(field) == dict or type(field) == list:
                rule = get_field_rule(field, applying_field_rules)

                if not rule:
                    logging.error("No rule found for field " + str(content_part_key) + " - SKIP")
                    #logging.debug("Field Data: ")
                    #logging.debug(field)
                    result.append(field)
                    continue
                if "translation_type" in rule:
                    translation_type = rule["translation_type"]
                #If the key "translate" is in the rule - you can choose btw. json-array and raw translation. If not existing - raw translation is assumed
                if "translate" in rule:
                    if rule["translate"] == False:
                        result.append(field)
                        continue
                    if rule["translate"].lower() == "json-array":
                        field_data = get_array_data(field, rule["content_key"].split(".")) 

                        if len(field_data) > 1:
                            translation = get_call_translation_api(field_data, target_lang, source_lang, translation_type)
                            if not translation:
                                logging.error("[f_type: list, dict] - json-array -  Error while translating data! - Server doesnt respond as expected")
                                logging.debug("Input: ")
                                logging.debug(field_data)
                                logging.debug("Response type: " + str(type(translation)))
                                logging.debug("Response: '" + str(translation))
                                exit()
                        else:
                            translation = field_data
                        access_key = rule["content_key"].split(".")
                        field[access_key[0]][access_key[1]] = translation

                        result.append(field)
                        continue
                    elif rule["translate"].lower() == "raw":
                        translation = get_call_translation_api(field_data, target_lang, source_lang, translation_type)
                        if not translation:
                            logging.error("[f_type: list, dict] - RAW - Error while translating data! - Server doesnt respond as expected")
                            logging.debug("Input: ")
                            logging.debug(field_data)
                            logging.debug("Response type: " + str(type(translation)))
                            logging.debug("Response: '" + str(translation))
                            exit()
                        return translation
                field_data = get_array_data(field, rule["content_key"].split(".")) 
                translation = get_call_translation_api(field_data, target_lang, source_lang, translation_type)
                if not translation:
                    logging.error("[f_type: dict, list] Error while translating data! - Server doesnt respond as expected")
                    logging.debug("Input: ")
                    logging.debug(field_data)
                    logging.debug("Response type: " + str(type(translation)))
                    logging.debug("Response: '" + str(translation))
                    exit()
                access_key = rule["content_key"].split(".")
                field[access_key[0]][access_key[1]] = translation

                result.append(field)
                continue
            elif type(field) == str:
                #logging.debug("Use str. convert - Value is " + field)
                #If the value is a string - Translate raw
                field_data = field
                translation = get_call_translation_api(field_data, target_lang, source_lang, translation_type)
                if not translation:
                    logging.error("[f_type: Str] Error while translating data! - Server doesnt respond as expected")
                    logging.debug("Input: ")
                    logging.debug(field_data)
                    logging.debug("Response type: " + str(type(translation)))
                    logging.debug("Response: '" + str(translation))
                    exit()
                #logger.debug("Append to str array " + str(translation))
                result.append(translation)
            else:
                logging.error("Error while processing field! - unexcepted value type for field " + str(content_part_key))
                exit()

        return result
    elif type(content_part_value) == str:
        field_data = content_part_value
        if len(field_data) > 1:
            translation = get_call_translation_api(field_data, target_lang, source_lang, translation_type)
            if not translation:
                logging.error("[c_type: STR]Error while translating data! - Server doesnt respond as expected")
                logging.debug("Input: ")
                logging.debug(field_data)
                logging.debug("Response type: " + str(type(translation)))
                logging.debug("Response: '" + str(translation))
                exit()
            return translation    
        else:
            return field_data   
    else:
        logging.error("Currently only type list is supported!")
        return False

#Starting from here - Plain JSON Array received
#This function is used to translate one item (e.g. one article) to the lang provided as parameter
def translate_item(data, rules:list=None, target_lang="en", source_lang:str = "de"):
    #check if there are any data that can be used
    if not data:
        logging.debug("No Data provided! - Return")
        return False
    else:
        #This dict holds the translated result
        result = {}

        rule = get_rule(page_name=config["cms_api"]["page"], rules=rules)

        if not rule:
            logging.warning("No rule is mmatching for the current item!")
            return data
        
        #Iterate over the item (e.g. an article) and decide if it needs to be translated or not
        for field in data:
            field_name = field
            field_data = data[field]
            #logging.debug("\n Type of " + field_name  + " is " + str(type(field_data)) + "\n")
            if rule["wildcard_fields"] == True:
                if not field in rule["exceptions"]:
                    processed = get_process_field(field_name, field_data, rule, target_lang, source_lang)
                else:
                    #logging.debug("Field " + field + " is in exceptions list! - SKIP")
                    processed = field_data
            else:
                if field in rule["allowed_fields"]:
                    processed = get_process_field(field_name, field_data, rule, target_lang, source_lang)
                else:
                    #logging.debug("Field " + field + " is not allowed! - SKIP")
                    processed = field_data
            result[field] = processed

        return result

#This function is used to process one given content element and check it for all needed keys as well as modifying it if needed
def translate_element(element:list, target_lang:str="en", source_lang:str="de"):
    try:
        #All selecteed data should be in the given element - extract them all in single variables and check if there are existing
        blueprint = None
        content = None
        publishing_state = None
        title = None
        template = None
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
        if "template" in element:
            template = element["template"]
        else:
            logging.warning("Key \"template\" does not exist in the given element!")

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
            if not expected_field in existing_fields:
                missing_fields.append(expected_field)
    
    if len(missing_fields) == 0:
        logging.info("All needed fields are existing in the current content set. Start preparation...")
        if not content["translation_enable"]:
                logging.info("Current item with title " + title + " is not enabled for translation - SKIP")
                return True
        
        #iterate over the content and check if there is translation needed and what needs to be dont
        logging.info("Start translation for item with title " + str(title))
        
        result = translate_item(data=content, rules=config["rules"], target_lang=target_lang, source_lang=source_lang)
        
        element["content"] = result
        logging.info("Element successfully translated")
        return element
        
        

        
    else:
        logging.error("Error while checking content for item with title '" + title + "' - Missing Keys: ")
        logging.error(missing_fields)
        return False

#Main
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
if not "translator_api" in config or not "cms_api" in config or not "target_lang" in config or not "rules" in config:
    logging.error("Missing key in config file! - Please read the manual!")
    exit(-1)

logging.info("Start fetching content...")


api_endpoint = urljoin(config["cms_api"]["target"], config["cms_api"]["endpoint"])
if config["cms_api"]:
    content_num:int|bool = fetch_total_number_of_content(api_endpoint, config["cms_api"]["page"], True, config["cms_api"]["api_username"], config["cms_api"]["api_password"])
else:
    content_num:int|bool = fetch_total_number_of_content(api_endpoint, config["cms_api"]["page"])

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
        if config["cms_api"]["api_user_needed"]:
            page_content = fetch_content(target=api_endpoint, page_identifier=config["cms_api"]["page"], page=current_page, limit=limit_execution, select={"id", "slug", "title", "content", "status", "blueprint", "template", "uuid"},api_user_needed=True, api_username=config["cms_api"]["api_username"], api_password=config["cms_api"]["api_password"])
        else:
            page_content = fetch_content(target=api_endpoint, page_identifier=config["cms_api"]["page"], page=current_page, limit=limit_execution, select={"id", "slug", "title", "content", "status", "blueprint", "template", "uuid"})
        if page_content == False:
            logging.error("Error while fetching content from page " + str(current_page) + " - SKIP page")
            continue

        for element in page_content:
            for lang in config["target_lang"]:
                if "fields" in lang and "lang_code" in lang and "fields" in lang and "check_marker" in lang["fields"] and "success_marker" in lang["fields"]:
                    page_uuid = str(element["uuid"]).replace("page://", "")
                    if config["cms_api"]["api_user_needed"]:
                        file_translated = fetch_file_translated(target=api_endpoint, page_identifier=config["cms_api"]["page"], page=page_uuid, lang_access_key=lang["fields"]["success_marker"], api_user_needed=True, api_username=config["cms_api"]["api_username"], api_password=config["cms_api"]["api_password"])
                    else:
                        file_translated = fetch_file_translated(target=api_endpoint, page_identifier=config["cms_api"]["page"], page=page_uuid, lang_access_key=lang["fields"]["success_marker"])

                    if file_translated:
                        logging.info("File " + element["slug"] + " is already translanted in " + lang["name"])
                        continue
                    else:
                        logging.info("Start " + lang["name"] + " translation")
                        #Translate one element
                        
                        processed_element = translate_element(element, target_lang=lang["lang_code"])

                        #if successfull upload in target lang
                        if type(processed_element) == bool and processed_element == False:
                            logging.error("Error while translating element!")
                            continue
                        elif type(processed_element) == bool and processed_element == True:
                            logging.info("Skip element! - Maybe it is not enabled for translation. This is no error!")
                            continue
                        if config["cms_api"]["api_user_needed"]:
                            page_content = post_content(headers={"x-language": lang["lang_code"]}, target=api_endpoint, page_identifier=config["cms_api"]["page"], children_id=processed_element["slug"], data=processed_element["content"], api_user_needed=True, api_username=config["cms_api"]["api_username"], api_password=config["cms_api"]["api_password"])
                        else:
                            page_content = post_content(headers={"x-language": lang["lang_code"]}, target=api_endpoint, page_identifier=config["cms_api"]["page"], children_id=processed_element["slug"], data=processed_element["content"])

                        if page_content:
                            logger.info("File successfully modified on CMS - Mark as translated")
                            success_marker_set = set_as_translated(target=api_endpoint, page_identifier=config["cms_api"]["page"], children_id=processed_element["slug"], translated_access_key=lang["fields"]["success_marker"], translated=True, api_user_needed=True, api_username=config["cms_api"]["api_username"], api_password=config["cms_api"]["api_password"])
                            if success_marker_set:
                                logger.info("File successfully translated - Continue")
                            else:
                                logger.error("Error while marking file as translated - API error")
                                exit()
                        else:
                            logger.error("Error while posting translated data to CMS!")
                            exit()
                else:
                    logging.error("Current Language Object does not conatin all needed keys! - Check config")
                    exit()

logging.info("Translation successfully ended")