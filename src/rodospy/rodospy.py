from owslib.wps import WebProcessingService
import os
import sqlite3
import shutil
from datetime import datetime, timedelta, timezone
from urllib.request import Request
from urllib.request import urlopen
import json
import codecs
import tempfile
import zipfile
from dateutil.parser import parse
from slugify import slugify
from xml.etree.ElementTree import XML, fromstring, tostring
import xml.etree.ElementTree as ET
import xml.dom.minidom as minidom
from pathlib import Path
import numpy as n
import geopandas as gpd
import shapely.geometry as sg
from shapely.geometry import Point, Polygon, LineString

# standard logging
import logging
logger = logging.getLogger('rodospy')
# set to INFO or WARNING in production environment
# set logging format
FORMAT = '%(asctime)-15s %(levelname)-6s %(message)s'
formatter = logging.Formatter(fmt=FORMAT)
# output to console
ch = logging.StreamHandler()
ch.setFormatter(formatter)
logger.addHandler(ch)

# URL fetching parameters
reader = codecs.getreader("utf-8")
xml_headers = { 'Content-Type': 'application/xml' }

# Add formatting and handlers as needed
owslib_log = logging.getLogger('owslib')
owslib_log.setLevel(logging.DEBUG)

# JRODOS metadata
feedstuff = {
    "fbel": "Beet leaves",
    "fbet": "Beet",
    "fbrr": "Brewing residues",
    "fmil": "Cow milk",
    "fdir": "Distilling residues",
    "fgre": "Grass extensive",
    "fgri": "Grass intensive",
    "fhye": "Hay extensive", 
    "fhyi": "Hay intensive", 
    "fmab": "Maize bulbs",
    "fmai": "Maize",
    "fmsu": "Milk substitute",
    "foat": "Oats",
    "fpot": "Potatoes",
    "frye": "Rye",
    "fsmm": "Skim milk",
    "fsba": "Spring barley",
    "fswh": "Spring wheat",
    "fwha": "Whey (acid)",
    "fwhr": "Whey (rennit)",
    "fwba": "Winter barley",
    "fwwh": "Winter wheat"
}

foodstuff = {
    "fbeb": "Beef (bull)",
    "fbec": "Beef (cow)",
    "fbee": "Beer",
    "fber": "Berries",
    "fbut": "Butter",
    "fcha": "Cheese (acid)",
    "fchr": "Cheese (ren.)",
    "fchi": "Chicken",
    "fcom": "Condensed milk",
    "fmil": "Cow milk", 
    "fcre": "Cream",
    "fegg": "Eggs",
    "fvef": "Fruit vegetables",
    "ffru": "Fruits",
    "fmig": "Goat milk",
    "flam": "Lamb",
    "fvel": "Leafy vegetables",
    "foat": "Oats",
    "fpor": "Pork",
    "fpot": "Potatoes",
    "fric": "Rice cool",
    "frih": "Rice hot",
    "fver": "Root vegetables",
    "fryb": "Rye bran",
    "fryf": "Rye flour",
    "fryw": "Rye whole",
    "frye": "Rye",
    "fmis": "Sheep milk",
    "fsba" : "Spring barley",
    "fswb" : "Spring wheat bran",
    "fsww" : "Spring wheat whole",
    "fswf" : "Spring wheat flour",
    "fswh" : "Spring wheat",
    "fvea": "Veal",
    "fwba" : "Winter barley",
    "fwwb" : "Winter wheat bran",
    "fwww" : "Winter wheat whole",
    "fwwf" : "Winter wheat flour",
    "fwwh" : "Winter wheat"
}
# dose foodstuff is same but with sum included
dose_foodstuff = foodstuff.copy()
dose_foodstuff["fsum"] = "all products (sum)"

organ = {
    "obos": "bone surface",
    "obre": "breast",
    "ocol": "colon",
    "oeff": "effective dose",
    "oliv": "liver",
    "olun": "lungs",
    "opan": "pancreas",
    "orbm": "red bone marrow",
    "oski": "skin",
    "osto": "stomach",
    "othr": "thyroid",
    "oute": "uterus"
}

nuclide_groups = {
    "nam1": "Am-241",
    "nces": "cesium isotopes",
    "niod": "iodine isotopes",
    "nstr": "strontium isotopes",
    "nalp": "alpha isotopes",
    "nbam": "Ba-137m",
    "nba0": "Ba-140",
    "ncm2": "Cm-242",
    "ncm4": "Cm-244",
    "ncs4": "Cs-134",
    "ncs6": "Cs-136",
    "ncs7": "Cs-137",
    "nii1": "I-131",
    "nii2": "I-132",
    "nii3": "I-133",
    "nii5": "I-135",
    "nkrm": "Kr-85m",
    "nkr5": "Kr-85",
    "nkr8": "Kr-88",
    "nla0": "La-140",
    "npu8": "Pu-238",
    "npu1": "Pu-241",
    "nrb8": "Rb-88",
    "nrh6": "Rh-106",
    "nru3": "Ru-103",
    "nru6": "Ru-106",
    "nsr9": "Sr-89",
    "nsr0": "Sr-90",
    "ntem": "Te-131m",
    "nte2": "Te-132",
    "nxe3": "Xe-133",
    "nxe5": "Xe-135",
    "nyy0": "Y-90",
    "nzr6": "Zr-95",
}
# nuclide doses contain also sum of all nuclides
dose_nuclides = nuclide_groups.copy()
dose_nuclides["nsum"] = "all nuclides"

ages = {
    "aadu": "adult",
    "ac01": "child 1y",
    "ac05": "child 5y",
    "ac10": "child 10y",
    "ac15": "child 15y"
}
inttimes = {
    "t07d": "7 days",
    "t14d": "14 days",
    "t30d": "30 days",
    "t03m": "3 months",
    "t06m": "6 months",
    "t01y": "1 year",
    "t02y": "2 years",
    "t05y": "5 years",
    "t50y": "50 years",
    "tlif": "lifetime",
    "Time": "time dependent"
}

# name and types of results
# 'type' means potential / normal living attribute
# inttime is integration time
dose_pathways = {
    "Cloud dose": "nuclide,dose_type",
    "Ground dose": "nuclide,dose_type,inttime",
    "Ground dose (shortterm)": "nuclide,dose_type",
    "Ingestion dose": "product,foodstuff,nuclide,inttime",
    "Inhalation dose FDMT": "nuclide,dose_type",
    "Resuspension dose": "nuclide,dose_type,inttime",
    "Skin dose": "nuclide,dose_type",
    "Total dose from all exposure except ingestion": "nuclide,dose_type,inttime",
    "Total dose from all pathways": "foodstuff,nuclide,dose_type,inttime"
}

dose_type = {
    "epot": "potential",
    "eexp": "normal living"
}

request_template = """<?xml version="1.0" encoding="UTF-8"?>
        <wps:Execute version="1.0.0" service="WPS" 
        xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xmlns="http://www.opengis.net/wps/1.0.0" 
          xmlns:wfs="http://www.opengis.net/wfs"
          xmlns:wps="http://www.opengis.net/wps/1.0.0" 
          xmlns:ows="http://www.opengis.net/ows/1.1"
          xmlns:gml="http://www.opengis.net/gml" 
          xmlns:ogc="http://www.opengis.net/ogc"
          xmlns:wcs="http://www.opengis.net/wcs/1.1.1" 
          xmlns:xlink="http://www.w3.org/1999/xlink"
          xsi:schemaLocation="http://www.opengis.net/wps/1.0.0 
          http://schemas.opengis.net/wps/1.0.0/wpsAll.xsd">
          <ows:Identifier>gs:JRodosGeopkgWPS</ows:Identifier>
          <wps:DataInputs>
            <wps:Input>
              <ows:Identifier>taskArg</ows:Identifier>
              <wps:Data>
                <wps:LiteralData>TASKARG</wps:LiteralData>
              </wps:Data>
            </wps:Input>
            <wps:Input>
              <ows:Identifier>dataitem</ows:Identifier>
              <wps:Data>
                <wps:LiteralData>DATAITEM</wps:LiteralData>
              </wps:Data>
            </wps:Input>
            <wps:Input>
              <ows:Identifier>columns</ows:Identifier>
              <wps:Data>
                <wps:LiteralData>COLUMNS</wps:LiteralData>
              </wps:Data>
            </wps:Input>
            <wps:Input>
              <ows:Identifier>vertical</ows:Identifier>
              <wps:Data>
                <wps:LiteralData>0</wps:LiteralData>
              </wps:Data>
            </wps:Input>
            <wps:Input>
              <ows:Identifier>threshold</ows:Identifier>
              <wps:Data>
                <wps:LiteralData>THRESHOLD</wps:LiteralData>
              </wps:Data>
            </wps:Input>
            <wps:Input>
              <ows:Identifier>includeSLD</ows:Identifier>
              <wps:Data>
                <wps:LiteralData>1</wps:LiteralData>
              </wps:Data>
            </wps:Input>     
          </wps:DataInputs>
          <wps:ResponseForm>
            <wps:RawDataOutput mimeType="application/zip">
              <ows:Identifier>result</ows:Identifier>
            </wps:RawDataOutput>
          </wps:ResponseForm>
        </wps:Execute>
"""

def datetime_parser(value):
    "datetime parser for json document"
    if isinstance(value, dict):
        for k, v in value.items():
            value[k] = datetime_parser(v)
    elif isinstance(value, list):
        for index, row in enumerate(value):
            value[index] = datetime_parser(row)
    elif isinstance(value, str) and value:
        try:
            value = parse(value)
        except (ValueError, AttributeError):
            pass
    return value

def from_rodos_nuclide(nuclide):
    "rodos nuclide has fixed string lenght"
    n = nuclide.split("-")
    n[0] = n[0].strip()
    n[1] = n[1].strip()
    return n[0] + "-" + n[1]

class RodosPyException(Exception):
    "Module specific exception"
    def __init__(self,message):
        self.message = message

    def __repr__(self):
        return self.message

class RodosConnection(object):
    """
    Setup JRodos database and Geoserver connection
    When initialized, connections are checked.
    The connection settings will be passed to other classes.
    """
    def __repr__(self):
        return ("<RodosConnection %s | %s>" % (self.wps, self.rest_url))

    def __init__(self,settings=None):
        "Initialize RODOS DB and WPS connection"
        logger.debug("Read settings from file")
        if settings==None:
            # try to read from config file
            raise RodosPyException( "No settings defined" )
        self.w = settings["wps"]
        self.wps = WebProcessingService(self.w["url"], 
                                        skip_caps=True)
        self.storage = self.w["file_storage"]
        self.r = settings["rest"]
        self.rest_url = self.r["url"]
        # check that connections are OK
        self.wps_capabilities = self.wps.getcapabilities()
        self.projects = self.get_projects()

    def refresh_projects(self):
        "get refreshed list of projects"
        self.projects = self.get_projects()

    def get_projects(self,
                     filters={}): # fetch the project list
        """
        Get listing of projects.
        Filters is a dictionary of project parameters.
        Possible dict values are: projectId, uid, name,
        description, username, modelchainname, extendedProjectInfo, 
        dateTimeCreated, dateTimeModified
        """
        # rest request
        response = urlopen( self.rest_url + "/projects" )
        res_data = json.loads(response.read().decode("utf-8"), object_hook=datetime_parser)
        if "content" in res_data:
            proj_dict = res_data["content"]
        elif "_embedded" in res_data and "projects" in res_data["_embedded"]:
            proj_dict = res_data["_embedded"]["projects"]
        else:
            proj_dict = res_data
        # create list of project classes
        projects = []
        for p in proj_dict:
            if filters.items()<=p.items():
                projects.append(Project(self,p))
        return projects

    def get_npps(self):
        """
        Get listing of Nuclear Power plants
        """
        response = urlopen( self.rest_url + "/npps" )
        res_data = json.loads(response.read().decode("utf-8"), object_hook=datetime_parser)
        if "content" in res_data:
            npp_dict = res_data["content"]
        elif "_embedded" in res_data:
            emb = res_data["_embedded"]
            npp_dict = None
            for k in emb:
                if k.lower() == "npps":
                    npp_dict = emb[k]
                    break
            if npp_dict is None:
                npp_dict = res_data
        else:
            npp_dict = res_data
        return npp_dict

class Project(object):
    """
    Create Project instance.
    project must be tuple generated by RodosConnection 
    or project uid
    """
    def __repr__(self):
        return ("<Project %s | %s>" % (self.name, self.modelchainname))

    def __init__(self,rodos,values):
        """
        Project class is created based on project id fetch from REST service
        project_id is integer
        """
        self.rodos = rodos
        for key in values:
            setattr(self,key,values[key])
        # load details only when necessary
        self.details_dict = None

    def load(self,vector_t_indices,vector_z_indices):
        """Load project metadata"""
        # request project details from rest service
        response = urlopen( self.rodos.rest_url + "/projects/{:d}".format(
            self.projectId))
        details_dict = json.load(reader(response),
                                 object_hook=datetime_parser)
        self.details_dict = details_dict
        # set metadata as attributes
        for key in details_dict:
            if (key not in ("tasks","extendedProjectInfo")):
                setattr(self,key,details_dict[key])
            elif key=="extendedProjectInfo":
                for key2 in details_dict[key]:
                    setattr(self,key2,details_dict[key][key2])
        # set source term nuclides as list
        try:
            self.sourcetermNuclides = self.sourcetermNuclides.split(",")
        except:
            logger.debug( "Source term info is missuing" )
            self.sourcetermNuclides = []
        self.tasks = []
        for t in details_dict["tasks"]:
            self.tasks.append ( Task(self,t,vector_t_indices,vector_z_indices) )

    def get_tasks(self, filters={},vector_t_indices=0,vector_z_indices=0):
        "Get tasks and filter by dictionary."
        if self.details_dict==None:
            self.load(vector_t_indices,vector_z_indices)
        tasks = []
        for t in self.details_dict["tasks"]:
            if filters.items()<=t.items():
                tasks.append ( Task(self,t,vector_t_indices,vector_z_indices) )
        return tasks

class Task(object):
    """
    JRodos Task instance. Contains single model run.
    """
    def __repr__(self):
        return ("<Task %s | %s>" % (self.modelwrappername, self.description))

    def __init__(self,project,tdict,vector_t_indices=0,vector_z_indices=0):
        self.rodos = project.rodos
        self.project = project
        self.dataitems = []
        for key in tdict:
            if key!="dataitems":
                setattr(self,key,tdict[key])
        self.dataitems_json = tdict["dataitems"] # use this for searchs?
        self.gridseries = []
        self.vectorseries = []
        for d in tdict["dataitems"]:
            if d["dataitem_type"]=="GridSeries":
                self.gridseries.append( GridSeries(self,d) )
            elif d["dataitem_type"]=="VectorGridSeries":
                for t_index in range(vector_t_indices):
                    for z_index in range(vector_z_indices):
                        self.vectorseries.append( VectorGridSeries(self,
                                                                   d,
                                                                   t_index,
                                                                   z_index) )

        # Supported models are Emergency, LSMC and FDMT

        if self.modelwrappername in ("LSMC","Emergency"):
            self.deposition = {}
            self.wet_deposition = {}
            self.dry_deposition = {}
            self.air_concentration = {}
            self.time_integrated_air_concentration = {}
            self.total_deposition = {}
            self.ground_gamma_dose_rate = {}
            self.total_dose = {}
            self.cloud_dose = {}
            self.ground_dose = {}
            self.inhalation_dose = {}
            self.skin_dose = {}
            self.wind_field = {}
            
            # classify grid series to dictionaries
            for i in self.gridseries:
                try:
                    i.nuclide = from_rodos_nuclide(i.name)
                except (IndexError,AttributeError) as error: # not nuclide dependent
                    i.nuclide = None
                if i.groupname=="ground.contamination":
                    self.deposition[i.nuclide] = i
                elif i.groupname=="ground.contamination.wet":
                    self.wet_deposition[i.nuclide] = i
                elif i.groupname=="ground.contamination.dry":
                    self.dry_deposition[i.nuclide] = i
                elif i.groupname=="air.concentration.near.ground.surface":
                    self.air_concentration[i.nuclide] = i
                elif i.groupname==\
                    "air.concentration.time.integrated.near.ground.surface":
                    self.time_integrated_air_concentration[i.nuclide] = i
                elif i.groupname=="air.concentration.instantaneous.exceeded":
                    self.concentration_exceeded = i
                elif i.groupname=="Graphical_Aerosol":
                    self.total_deposition["aerosol"] = i
                elif i.groupname=="Graphical_Iodine":
                    self.total_deposition["iodine"] = i
                elif i.groupname=="total.gamma.dose.rate":
                    self.total_gamma_dose_rate = i
                elif i.groupname=="DOSRCL":
                    self.cloud_total_gamma_dose_rate = i
                elif i.groupname=="DRNUGR":
                    self.ground_gamma_dose_rate[i.nuclide] = i
                elif i.groupname=="total.dose":
                    self.total_dose[i.name] = i
                elif i.groupname=="cloud.dose":
                    self.cloud_dose[i.name] = i
                elif i.groupname=="ground.dose":
                    self.ground_dose[i.name] = i
                elif i.groupname=="inhalation.dose":
                    self.inhalation_dose[i.name] = i
                elif i.groupname=="skin.dose":
                    self.skin_dose[i.name] = i
                elif i.groupname=="cloud.arrival.time":
                    self.cloud_arrival_time = i
                elif i.groupname=="cloud.arrival.living.time":
                    self.cloud_leaving_time = i
                elif i.groupname=="total.dose.nuclide.specific":
                    try:
                        key = from_rodos_nuclide(i.name)
                    except (IndexError,AttributeError) as error: # not nuclide 
                        pass
                    else:
                        self.total_dose[key] = i
                elif i.groupname=="Environmental_Uniform_Landuse":
                    self.land_use = i
                elif i.groupname=="MPPtoADM_istabG":
                    self.stability_class = i
                elif i.groupname=="Environmental_Region":
                    self.region = i
            # classify also vector data
            # TODO: add soma more
            for i in self.vectorseries:
                if i.groupname=="WindFields_WindFields":
                    self.wind_field["{}_{}".format(i.time_index,i.z_index)] = i

        # food chain related
        if self.modelwrappername in ("FDMT","Emergency"):
            self.feedstuff_activity = {}
            self.foodstuff_activity = {}
            self.longer_term_dose = {}
            #self.foodstuff_screening = 
            for i in self.gridseries:
                datapath = i.datapath.split("=;=")
                # skip unnecessary data items
                if "Environmental" in i.datapath:
                    continue
                # read metadata from tree
                dataitem = datapath[4]
                tree = datapath[-1].split("._")
                tree_str = []
                for tree_item in tree:
                    tree_str.append(tree_item.split(".")[-1][:4])
                # feedstuff 
                # Screening occurs twice in JSON response?
                if dataitem=="Screening":
                    self.foodstuff_screening = i
                # feedstuff related data items
                elif dataitem=="Feedstuff activities":
                    f = feedstuff.get(tree_str[0], tree_str[0])
                    if not f in self.feedstuff_activity:
                        self.feedstuff_activity[f] = {}
                    if "pro" in tree_str[1]:
                        p = "processed"
                    else:
                        p = "raw products"
                    if not p in  self.feedstuff_activity[f]:
                        self.feedstuff_activity[f][p] = {}
                    n = nuclide_groups.get(tree_str[2], tree_str[2])
                    if not n in  self.feedstuff_activity[f][p]:
                        self.feedstuff_activity[f][p][n] = {}
                    t = dose_type.get(tree_str[3], tree_str[3])
                    if not t in  self.feedstuff_activity[f][p][n]:
                        self.feedstuff_activity[f][p][n][t] = {}
                    if "tmax" in tree[4]:
                        m = "max values"
                    else:
                        m = "time dependence"
                        # TODO: Time dependent results "on hold" until the WPS
                        # service is fixed
                        continue
                    self.feedstuff_activity[f][p][n][t][m] = i
                # foodstuff (very similar to feedstuff)
                elif dataitem=="Foodstuff activities":
                    f = foodstuff.get(tree_str[0], tree_str[0])
                    if not f in self.foodstuff_activity:
                        self.foodstuff_activity[f] = {}
                    if "pro" in tree_str[1]:
                        p = "processed"
                    else:
                        p = "raw products"
                    if not p in self.foodstuff_activity[f]:
                        self.foodstuff_activity[f][p] = {}
                    n = nuclide_groups.get(tree_str[2], tree_str[2])
                    if not n in  self.foodstuff_activity[f][p]:
                        self.foodstuff_activity[f][p][n] = {}
                    t = dose_type.get(tree_str[3], tree_str[3])
                    if not t in self.foodstuff_activity[f][p][n]:
                        self.foodstuff_activity[f][p][n][t] = {}
                    if "tmax" in tree_str[4]:
                        m = "max values"
                    else:
                        m = "time dependence"
                        # TODO: Time dependent results "on hold" until the WPS
                        # service is fixed
                        continue
                    self.foodstuff_activity[f][p][n][t][m] = i
                # longer term doses
                elif dataitem in dose_pathways:
                    d = dataitem
                    result_type = dose_pathways[d]
                    # every result has organ 
                    if not d in self.longer_term_dose:
                        self.longer_term_dose[d] = {}
                    o = organ.get(tree_str[0], tree_str[0])
                    if not o in  self.longer_term_dose[d]:
                        self.longer_term_dose[d][o] = {}
                    if result_type=="product,foodstuff,nuclide,inttime": # ingestion
                        if "pro" in tree[1]:
                            p = "processed"
                        else:
                            p = "raw products"
                        if not p in self.longer_term_dose[d][o]:
                            self.longer_term_dose[d][o][p] = {}
                        f = dose_foodstuff.get(tree_str[2], tree_str[2])
                        if not f in self.longer_term_dose[d][o][p]:
                            self.longer_term_dose[d][o][p][f] = {}
                        n = dose_nuclides.get(tree_str[3], tree_str[3])
                        if not n in self.longer_term_dose[d][o][p][f]:
                            self.longer_term_dose[d][o][p][f][n] = {}
                        a = ages.get(tree_str[4], tree_str[4])
                        if not a in self.longer_term_dose[d][o][p][f][n]:
                            self.longer_term_dose[d][o][p][f][n][a] = {}
                        it = inttimes.get(tree_str[5], tree_str[5])
                        # TODO: time dependent results temporarily disabled
                        if it=="time dependent":
                            continue
                        self.longer_term_dose[d][o][p][f][n][a][it] = i
                    elif result_type=="nuclide,dose_type": # cloud, skin, groud (short)
                        n = dose_nuclides.get(tree_str[1], tree_str[1])
                        if not n in self.longer_term_dose[d][o]:
                            self.longer_term_dose[d][o][n] = {}
                        a = ages.get(tree_str[2], tree_str[2])
                        if not a in self.longer_term_dose[d][o][n]:
                            self.longer_term_dose[d][o][n][a] = {}
                        dt = dose_type.get(tree_str[3], tree_str[3])
                        self.longer_term_dose[d][o][n][a][dt] = i
                    elif result_type=="nuclide,dose_type,inttime": # ground
                        n = dose_nuclides.get(tree_str[1], tree_str[1])
                        if not n in self.longer_term_dose[d][o]:
                            self.longer_term_dose[d][o][n] = {}
                        a = ages.get(tree_str[2], tree_str[2])
                        if not a in self.longer_term_dose[d][o][n]:
                            self.longer_term_dose[d][o][n][a] = {}
                        dt = dose_type.get(tree_str[3], tree_str[3])
                        if not dt in self.longer_term_dose[d][o][n][a].keys():
                            self.longer_term_dose[d][o][n][a][dt] = {}
                        it = inttimes.get(tree_str[4], tree_str[4])
                        # TODO: time dependent results temporarily disabled
                        if it=="time dependent":
                            continue
                        self.longer_term_dose[d][o][n][a][dt][it] = i
                    elif result_type=="foodstuff,nuclide,dose_type,inttime":
                        # ['oeff', 'fsum', 'niod', 'aadu', 'epot', 'Time']
                        f = dose_foodstuff.get(tree_str[1], tree_str[1])
                        if not f in self.longer_term_dose[d][o]:
                            self.longer_term_dose[d][o][f] = {}
                        n = dose_nuclides.get(tree_str[2], tree_str[2])
                        if not n in self.longer_term_dose[d][o][f]:
                            self.longer_term_dose[d][o][f][n] = {}
                        a = ages.get(tree_str[3], tree_str[3])
                        if not a in self.longer_term_dose[d][o][f][n].keys():
                            self.longer_term_dose[d][o][f][n][a] = {}
                        dt = dose_type[tree_str[4]]
                        if not dt in self.longer_term_dose[d][o][f][n][a]:
                            self.longer_term_dose[d][o][f][n][a][dt] = {}
                        it = inttimes[tree_str[5]]
                        # TODO: time dependent results temporarily disabled
                        if it=="time dependent":
                            continue
                        self.longer_term_dose[d][o][f][n][a][dt][it] = i

                    
class GridSeries(object):
    "Series of grid results"
    def __repr__(self):
        return ("<GridSeries %s>" % (self.pretty_name))

    def __init__(self,task,ddict):
        self.task = task
        self.project = task.project
        self.rodos = task.rodos
        self.gpkgfile = None
        for key in ddict:
            setattr(self,key,ddict[key])
        try:
            self.pretty_name = self.groupname + "/" + self.name.replace("Tree._Tree.","/")[5:]
        except TypeError:
            self.pretty_name = self.groupname + "/" + "unknown" 
        self.output_dir = "{}/{}{}/{}/{}".format(self.rodos.storage,
                                               slugify(self.task.project.name),
                                               slugify(str(task.project.dateTimeModified)),
                                               slugify(self.task.project.modelchainname),
                                               slugify(self.datapath))

    def times(self):
        "Read timestamps of data"
        gdf = gpd.read_file(self.gpkg_file(), layer="data")
        if "Time" not in gdf.columns:
            return []
        raw_times = sorted(gdf["Time"].dropna().unique())
        times = []
        for t in raw_times:
            if isinstance(t, (int, float, n.integer, n.floating)):
                dt = datetime.fromtimestamp(int(t), timezone.utc)
            elif isinstance(t, datetime):
                dt = t
            elif isinstance(t, n.datetime64):
                dt = t.astype('M8[s]').astype(datetime)
            else:
                try:
                    dt = datetime.fromtimestamp(int(t), timezone.utc)
                except Exception:
                    dt = parse(str(t))
            if dt not in times:
                times.append(dt)
        return times

    def levels(self):
        "TODO"
        return []

    def get_filepath(self,time_columns="0-"):
        """
        Generate filepath if check if it does exists
        By default all the timestamps are extracted 
        """
        if not os.path.isdir(self.output_dir):
            if ("Cloud arriv" in self.datapath or "Cloud lea" in self.datapath):
                threshold = -1
            else:
                threshold = 1e-15
            filename = self._save_gpkg(None,True,threshold,time_columns)
        return self.output_dir
    
    def gpkg_file(self,time_columns="0-"):
        "get full path of gpkg file"
        filelist = os.listdir( self.get_filepath(time_columns) ) 
        for filename in filelist:
            if filename.split(".")[-1]=="gpkg":
                break
        return self.get_filepath(time_columns) + "/" + filename

    def sld_file(self):
        "get full path of sld file"
        filelist = os.listdir( self.get_filepath() ) 
        for filename in filelist:
            if filename.split(".")[-1]=="sld":
                break
        return self.get_filepath() + "/" + filename
    
    def _save_gpkg(self,output_dir=None,force=True,threshold=None,time_columns="0-"):
        "Read and save GeoPackage file from WPS service"
        if output_dir==None:
            output_dir = self.output_dir
        wps_input = [
                ('taskArg', 
                 "project='{}'&amp;model='{}'".format(self.task.project.name,\
                                                      self.task.modelwrappername)),
                ('dataitem',
                 "path='%s'" % self.datapath),
                ('columns', time_columns), 
                ('vertical', "0"), # TODO: think!
                ('includeSLD', "1")
            ]
        if threshold!=None:
            wps_input.append ( ('threshold', str(threshold) ) )
        else:
            wps_input.append ( ('threshold', str(threshold) ) )
        x = "{}".format(request_template)
        x = x.replace("TASKARG",wps_input[0][1])
        x = x.replace("DATAITEM",wps_input[1][1])
        x = x.replace("COLUMNS",wps_input[2][1])
        x = x.replace("THRESHOLD",wps_input[5][1])
        #wps_run = self.rodos.wps.execute('gs:JRodosGeopkgWPS',wps_input)
        req = Request ( self.rodos.w["url"],
                        data = x.encode(), 
                        headers = xml_headers)
        logger.debug ( "Execute WPS with values %s" % (str(wps_input)) )
        response = urlopen( req )
        temp = tempfile.NamedTemporaryFile() #2
        try:
            resp_file = open(temp.name, "wb")
            resp_file.write( response.read() )
            resp_file.close()
            Path(output_dir).mkdir(parents=True, exist_ok=True)
            try:
                with zipfile.ZipFile(temp.name, 'r') as zip_ref:
                    zip_ref.extractall(output_dir)
            except zipfile.BadZipFile:
                logger.error ( "Something went wrong" )
                os.rmdir ( output_dir )
                raise RodosPyException ( open(temp.name).read()  )
        finally:
            temp.close() 
        self.filepath = output_dir
        return self.filepath

    def envelope(self):
        "Get the bbox of data"
        gdf = gpd.read_file(self.gpkg_file(), layer="grid")
        minx, miny, maxx, maxy = gdf.total_bounds
        return (minx, maxx, miny, maxy)

    def max(self, time_value=None):
        """
        Get max value and its lon/lat location
        Filter by time value is supported.
        """
        gdf = gpd.read_file(self.gpkg_file(), layer="view")
        if time_value is not None and "Time" in gdf.columns:
            if isinstance(time_value, datetime):
                epoch_time = int(time_value.timestamp())
                time_str = time_value.strftime("%Y-%m-%dT%H:%M:%SZ")
            else:
                epoch_time = int(time_value)
                time_str = str(time_value)
            gdf = gdf[(gdf["Time"] == epoch_time) | (gdf["Time"] == time_str) | (gdf["Time"] == time_value)]

        if gdf.empty:
            return (0, (None, None), None)

        max_row = gdf.loc[gdf["Value"].idxmax()]
        max_value = float(max_row["Value"])

        if max_value > 0:
            geom = max_row.geometry
            if gdf.crs is not None:
                geom_wgs84 = gpd.GeoSeries([geom], crs=gdf.crs).to_crs("EPSG:4326").iloc[0]
            else:
                geom_wgs84 = geom
            
            point = geom_wgs84.representative_point()
            lon, lat = float(point.x), float(point.y)

            t_val = max_row.get("Time")
            if isinstance(t_val, (int, float, n.integer, n.floating)) and t_val > 0:
                timestamp = datetime.fromtimestamp(int(t_val), timezone.utc)
            elif isinstance(t_val, datetime):
                timestamp = t_val
            elif isinstance(t_val, n.datetime64):
                timestamp = t_val.astype('M8[s]').astype(datetime)
            elif isinstance(t_val, str):
                try:
                    timestamp = parse(t_val)
                except Exception:
                    timestamp = None
            else:
                timestamp = None
        else:
            lon, lat = None, None
            timestamp = None

        return (max_value, (lon, lat), timestamp)

    def areaExceeding(self, value, time_value=None):
        "calculate area where value is exceeded"
        gdf = gpd.read_file(self.gpkg_file(), layer="view")
        if time_value is not None and "Time" in gdf.columns:
            if isinstance(time_value, datetime):
                epoch_time = int(time_value.timestamp())
                time_str = time_value.strftime("%Y-%m-%dT%H:%M:%SZ")
            else:
                epoch_time = int(time_value)
                time_str = str(time_value)
            gdf = gdf[(gdf["Time"] == epoch_time) | (gdf["Time"] == time_str) | (gdf["Time"] == time_value)]

        gdf = gdf[gdf["Value"] > value]
        if gdf.empty:
            return 0.0
        return float(gdf.geometry.area.sum())

    def timeSeries(self, lon, lat):
        "extract time series in single point"
        grid_gdf = gpd.read_file(self.gpkg_file(), layer="grid")
        point_wgs84 = gpd.GeoSeries([Point(lon, lat)], crs="EPSG:4326")
        if grid_gdf.crs is not None:
            point_target = point_wgs84.to_crs(grid_gdf.crs).iloc[0]
        else:
            point_target = point_wgs84.iloc[0]

        match = grid_gdf[grid_gdf.geometry.intersects(point_target)]
        if match.empty:
            return None

        cell = match.iloc[0]["Cell"]

        view_gdf = gpd.read_file(self.gpkg_file(), layer="view")
        view_match = view_gdf[view_gdf["Cell"] == cell]

        values = {}
        for _, row in view_match.iterrows():
            t_val = row["Time"]
            v_val = float(row["Value"])
            values[t_val] = v_val

        x = []
        y = []
        for key in sorted(values.keys()):
            if isinstance(key, (int, float, n.integer, n.floating)):
                dt = datetime.fromtimestamp(int(key), timezone.utc)
            elif isinstance(key, datetime):
                dt = key
            elif isinstance(key, n.datetime64):
                dt = key.astype('M8[s]').astype(datetime)
            else:
                try:
                    dt = parse(str(key))
                except Exception:
                    dt = key
            x.append(dt)
            y.append(values[key])

        return {
            "times": x,
            "values": y,
            "unit": getattr(self, "unit", ""),
            "title": "{} at point ({},{})".format(self.name, f"{lon:.3f}", f"{lat:.3f}")
        }

    def getBbox(self):
        "Get bounding box of data"
        gdf = gpd.read_file(self.gpkg_file(), layer="grid")
        minx, miny, maxx, maxy = gdf.total_bounds
        return (minx, miny, maxx, maxy)

    def getLonLatBoundaries(self):
        "get data boundaries"
        gdf = gpd.read_file(self.gpkg_file(), layer="grid")
        if gdf.crs is not None:
            gdf_wgs84 = gdf.to_crs("EPSG:4326")
        else:
            gdf_wgs84 = gdf
        minx, miny, maxx, maxy = gdf_wgs84.total_bounds
        return (minx, miny, maxx, maxy)

    def getCentroid(self):
        "Get data bounding box centroid"
        bbox = self.getBbox()
        poly = Polygon([(bbox[0], bbox[1]), (bbox[0], bbox[3]), (bbox[2], bbox[3]), (bbox[2], bbox[1])])
        return poly.centroid

    def valueAtDistance(self, center_lon, center_lat, distance_in_km):
        "get maximum value in the distance of X meters. Center must be given also."
        gdf = gpd.read_file(self.gpkg_file(), layer="view")
        center_wgs84 = gpd.GeoSeries([Point(center_lon, center_lat)], crs="EPSG:4326")
        if gdf.crs is not None:
            center_target = center_wgs84.to_crs(gdf.crs).iloc[0]
        else:
            center_target = center_wgs84.iloc[0]

        cx, cy = center_target.x, center_target.y
        radius_m = distance_in_km * 1000.0
        angles = n.radians(n.linspace(0, 360, 720))
        circle_x = cx + radius_m * n.cos(angles)
        circle_y = cy + radius_m * n.sin(angles)
        circle_line = LineString(n.column_stack([circle_x, circle_y]))

        intersecting = gdf[gdf.geometry.intersects(circle_line)]
        values = list(intersecting["Value"])

        if not values:
            return {
                "max": None, "average": None, "min": None, "median": None,
                "percentile_90": None, "percentile_95": None, "percentile_80": None
            }
        else:
            V = n.asarray(values)
            return {
                "max": n.amax(V), "average": n.average(V), "min": n.amin(V),
                "median": n.percentile(V, 50), "percentile_90": n.percentile(V, 90),
                "percentile_95": n.percentile(V, 95), "percentile_80": n.percentile(V, 80)
            }

    def save_as_shapefile(self, output_dir=None, file_prefix="out", timestamp=None):
        "Save as shape file. Can be used in map plotting etc"
        gdf = gpd.read_file(self.gpkg_file(), layer="view")
        if timestamp is not None and "Time" in gdf.columns:
            if isinstance(timestamp, datetime):
                epoch_time = int(timestamp.timestamp())
                time_str = timestamp.strftime("%Y-%m-%dT%H:%M:%SZ")
            else:
                epoch_time = int(timestamp)
                time_str = str(timestamp)
            gdf = gdf[(gdf["Time"] == epoch_time) | (gdf["Time"] == time_str) | (gdf["Time"] == timestamp)]

        Path(output_dir).mkdir(parents=True, exist_ok=True)
        shapefile_path = os.path.join(output_dir, f"{file_prefix}.shp")

        if gdf.crs is not None:
            gdf = gdf.to_crs("EPSG:4326")

        cols_to_keep = [c for c in ["Cell", "Time", "Value", "geometry"] if c in gdf.columns]
        gdf_export = gdf[cols_to_keep]

        if os.path.exists(shapefile_path):
            base = os.path.splitext(shapefile_path)[0]
            for ext in ['.shp', '.shx', '.dbf', '.prj', '.cpg']:
                if os.path.exists(base + ext):
                    os.remove(base + ext)

        gdf_export.to_file(shapefile_path, driver="ESRI Shapefile")
        return shapefile_path

    def save_as_gpkg_file(self, output_dir=None, file_prefix="out", filename=None, timestamp=None):
        "Save as GeoPackage file converting integer timestamps to QGIS4 compliant DateTime format"
        if filename is not None:
            target_file = os.path.abspath(filename)
        elif output_dir is not None:
            if output_dir.endswith(".gpkg"):
                target_file = os.path.abspath(output_dir)
            else:
                target_file = os.path.abspath(os.path.join(output_dir, f"{file_prefix}.gpkg"))
        else:
            target_file = os.path.abspath(os.path.join(self.output_dir, f"{file_prefix}.gpkg"))

        Path(os.path.dirname(target_file)).mkdir(parents=True, exist_ok=True)
        src_file = self.gpkg_file()

        if os.path.abspath(src_file) != target_file:
            shutil.copyfile(src_file, target_file)

        conn = sqlite3.connect(target_file)
        c = conn.cursor()

        c.execute("SELECT name, sql FROM sqlite_master WHERE type='view'")
        views = c.fetchall()
        for v_name, _ in views:
            c.execute(f'DROP VIEW IF EXISTS "{v_name}"')

        c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'gpkg_%' AND name != 'sqlite_sequence'")
        tables = [r[0] for r in c.fetchall()]

        for tbl in tables:
            c.execute(f'PRAGMA table_info("{tbl}")')
            cols = c.fetchall()

            time_col = None
            for col in cols:
                col_name = col[1]
                if col_name.lower() in ('time', 'timestamp', 'datetime'):
                    time_col = col_name
                    break

            if not time_col:
                continue

            c.execute(f'SELECT "{time_col}" FROM "{tbl}" WHERE "{time_col}" IS NOT NULL LIMIT 1')
            sample = c.fetchone()
            if not sample:
                continue
            sample_val = sample[0]

            is_epoch = False
            if isinstance(sample_val, (int, float)):
                is_epoch = True
            elif isinstance(sample_val, str) and sample_val.isdigit():
                is_epoch = True

            if not is_epoch and timestamp is None:
                continue

            c.execute(f'SELECT name, sql FROM sqlite_master WHERE type="index" AND tbl_name="{tbl}" AND sql IS NOT NULL')
            indices = c.fetchall()

            col_defs = []
            col_names = []
            for col in cols:
                c_name, c_type, c_notnull, c_dflt, c_pk = col[1], col[2], col[3], col[4], col[5]
                col_names.append(c_name)
                if c_name == time_col:
                    c_type = 'DATETIME'

                definition = f'"{c_name}" {c_type}'
                if c_pk == 1:
                    definition += ' PRIMARY KEY AUTOINCREMENT'
                if c_notnull:
                    definition += ' NOT NULL'
                if c_dflt is not None:
                    definition += f' DEFAULT {c_dflt}'
                col_defs.append(definition)

            create_sql = f'CREATE TABLE "{tbl}" (\n  ' + ',\n  '.join(col_defs) + '\n)'

            temp_tbl = f"{tbl}_old_tmp"
            c.execute(f'ALTER TABLE "{tbl}" RENAME TO "{temp_tbl}"')
            c.execute(create_sql)

            col_names_str = ', '.join([f'"{cn}"' for cn in col_names])
            c.execute(f'SELECT {col_names_str} FROM "{temp_tbl}"')
            rows = c.fetchall()

            time_col_idx = col_names.index(time_col)
            converted_rows = []

            filter_ts = None
            if timestamp is not None:
                if isinstance(timestamp, datetime):
                    filter_ts = int(timestamp.timestamp())
                elif isinstance(timestamp, (int, float)):
                    filter_ts = int(timestamp)

            for r in rows:
                r_list = list(r)
                val = r_list[time_col_idx]

                if val is not None:
                    val_num = None
                    if isinstance(val, (int, float)):
                        val_num = int(val)
                    elif isinstance(val, str) and val.isdigit():
                        val_num = int(val)

                    if filter_ts is not None and val_num is not None and val_num != filter_ts:
                        continue

                    if val_num is not None:
                        dt = datetime.fromtimestamp(val_num, timezone.utc)
                        r_list[time_col_idx] = dt.strftime('%Y-%m-%dT%H:%M:%SZ')
                    elif isinstance(val, datetime):
                        r_list[time_col_idx] = val.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

                converted_rows.append(r_list)

            placeholders = ', '.join(['?'] * len(col_names))
            c.executemany(f'INSERT INTO "{tbl}" ({col_names_str}) VALUES ({placeholders})', converted_rows)
            c.execute(f'DROP TABLE "{temp_tbl}"')

            for idx_name, idx_sql in indices:
                c.execute(idx_sql)

        for v_name, v_sql in views:
            c.execute(v_sql)

        conn.commit()
        conn.close()
        return target_file

    def save_sld_as(self, output_dir=None, file_prefix="out", filename=None, layer_name="view"):
        "Save SLD file fixed for QGIS4 compatibility"
        if filename is not None:
            target_file = os.path.abspath(filename)
        elif output_dir is not None:
            if output_dir.endswith(".sld"):
                target_file = os.path.abspath(output_dir)
            else:
                target_file = os.path.abspath(os.path.join(output_dir, f"{file_prefix}.sld"))
        else:
            target_file = os.path.abspath(os.path.join(self.output_dir, f"{file_prefix}.sld"))

        Path(os.path.dirname(target_file)).mkdir(parents=True, exist_ok=True)
        src_file = self.sld_file()

        tree = ET.parse(src_file)
        root = tree.getroot()

        def strip_ns(tag):
            return tag.split('}')[-1] if '}' in tag else tag

        def clean_tree(elem):
            elem.tag = strip_ns(elem.tag)
            elem.attrib = {strip_ns(k): v for k, v in elem.attrib.items()}
            for child in list(elem):
                clean_tree(child)

        clean_tree(root)

        if root.tag == 'UserStyle':
            user_style = root
        elif root.tag == 'StyledLayerDescriptor':
            user_style = root.find('.//UserStyle')
            if user_style is None:
                user_style = root
        else:
            user_style = root

        for elem in user_style.iter('CssParameter'):
            lit = elem.find('Literal')
            if lit is not None and lit.text is not None:
                elem.text = lit.text.strip()
                elem.remove(lit)

        SLD_NS = 'http://www.opengis.net/sld'
        OGC_NS = 'http://www.opengis.net/ogc'

        OGC_TAGS = {'Filter', 'PropertyIsBetween', 'PropertyIsGreaterThanOrEqualTo',
                    'PropertyIsLessThanOrEqualTo', 'PropertyIsEqualTo', 'PropertyIsNotEqualTo',
                    'PropertyIsLessThan', 'PropertyIsGreaterThan', 'PropertyIsNull', 'PropertyIsLike',
                    'PropertyName', 'LowerBoundary', 'UpperBoundary', 'Literal', 'And', 'Or', 'Not'}

        def rebuild_with_ns(elem):
            tag = elem.tag
            if tag in OGC_TAGS:
                new_elem = ET.Element(f'{{{OGC_NS}}}{tag}', elem.attrib)
            else:
                new_elem = ET.Element(f'{{{SLD_NS}}}{tag}', elem.attrib)
            new_elem.text = elem.text
            new_elem.tail = elem.tail
            for child in elem:
                new_elem.append(rebuild_with_ns(child))
            return new_elem

        sld_root = ET.Element(f'{{{SLD_NS}}}StyledLayerDescriptor', {
            'version': '1.0.0',
        })

        named_layer = ET.SubElement(sld_root, f'{{{SLD_NS}}}NamedLayer')
        name_elem = ET.SubElement(named_layer, f'{{{SLD_NS}}}Name')
        name_elem.text = layer_name

        new_user_style = rebuild_with_ns(user_style)
        named_layer.append(new_user_style)

        ET.register_namespace('', SLD_NS)
        ET.register_namespace('ogc', OGC_NS)

        xml_raw = ET.tostring(sld_root, encoding='utf-8')
        dom = minidom.parseString(xml_raw)
        pretty_xml = dom.toprettyxml(indent='  ', encoding='utf-8')

        clean_lines = [line for line in pretty_xml.decode('utf-8').splitlines() if line.strip()]
        final_xml = '\n'.join(clean_lines) + '\n'

        with open(target_file, 'w', encoding='utf-8') as f:
            f.write(final_xml)

        return target_file

    save_as_sld = save_sld_as

class VectorGridSeries(object):
    "Series of vector grid results"
    # TODO: This is workaround only

    def __init__(self,task,ddict,time_index=0,z_index=0):
        self.task = task
        self.project = task.project
        self.rodos = task.rodos
        self.gpkgfile = None
        self.time_index = time_index
        self.z_index  = z_index
        for key in ddict:
            setattr(self,key,ddict[key])
        self.output_dir = "{}/{}{}/{}/{}".format(self.rodos.storage,
                                               slugify(self.task.project.name),
                                               slugify(str(task.project.dateTimeModified)),
                                               slugify(self.task.project.modelchainname),
                                               slugify(self.datapath))

    def __repr__(self):
        return ("<VectorGridSeries %s | %s t: %i, z: %i>" % (self.groupname, 
                                                             self.name,
                                                             self.time_index,
                                                             self.z_index))

    def get_filepath(self,time_columns="0-"):
        "generate filepath if check if it does exists"
        if not os.path.isdir(self.output_dir):
            threshold = 1e-15
            self._save_gpkg(None,True,threshold)
        return self.output_dir
    
    def gpkg_file(self):
        "get full path of gpkg file"
        filelist = os.listdir( self.get_filepath() ) 
        for filename in filelist:
            if filename.split(".")[-1]=="gpkg":
                break
        return self.get_filepath() + "/" + filename

    def sld_file(self):
        "get full path of sld file"
        filelist = os.listdir( self.get_filepath() ) 
        for filename in filelist:
            if filename.split(".")[-1]=="sld":
                break
        return self.get_filepath() + "/" + filename
    
    def _save_gpkg(self,output_dir=None,force=True,threshold=None):
        "Read and save GeoPackage file from WPS service"
        if output_dir==None:
            output_dir = self.output_dir
        wps_input = [
                ('taskArg', 
                 "project='{}'&amp;model='{}'".format(self.task.project.name,\
                                                      self.task.modelwrappername)),
                ('dataitem',
                 "path='%s'" % self.datapath),
                ('columns', str(self.time_index) ),
                ('vertical', str(self.z_index)),
                ('includeSLD', "1")
            ]
        if threshold!=None:
            wps_input.append ( ('threshold', str(threshold) ) )
        else:
            wps_input.append ( ('threshold', str(threshold) ) )
        x = "{}".format(request_template)
        x = x.replace("TASKARG",wps_input[0][1])
        x = x.replace("DATAITEM",wps_input[1][1])
        x = x.replace("COLUMNS",wps_input[2][1])
        x = x.replace("THRESHOLD",wps_input[5][1])
        req = Request ( self.rodos.w["url"],
                        data = x.encode(), 
                        headers = xml_headers)
        logger.debug ( "Execute WPS with values %s" % (str(wps_input)) )
        response = urlopen( req )
        temp = tempfile.NamedTemporaryFile() #2
        try:
            resp_file = open(temp.name, "wb")
            resp_file.write( response.read() )
            resp_file.close()
            Path(output_dir).mkdir(parents=True, exist_ok=True)
            try:
                with zipfile.ZipFile(temp.name, 'r') as zip_ref:
                    zip_ref.extractall(output_dir)
            except zipfile.BadZipFile:
                logger.error ( "Something went wrong" )
                os.rmdir ( output_dir )
                raise RodosPyException ( open(temp.name).read()  )
        finally:
            temp.close() 
        self.filepath = output_dir
        return self.filepath

    save_sld_as = GridSeries.save_sld_as
    save_as_sld = save_sld_as
