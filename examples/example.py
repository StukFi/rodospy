settings = {
    "wps": {
        # URL for Geoserver WPS service
        # it's enough to change host and port
        "url": "http://localhost:8080/geoserver/wps",
        # Local storage of GeoPackage files, must be writeable
        # The directory will be created if it does not exist.
        "file_storage": "/tmp/jrodoswps"
    },
    "rest": {
        # TOMCAT rest service URL
        #"url": "http://localhost:8080/jrodos-rest-1.2-SNAPSHOT/jrodos"
        "url": "http://localhost:8700/jrodos"
    }
}
from rodospy import rodospy
import logging

# Configure the logging system
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# Create a logger instance for your current module
logger = logging.getLogger(__name__)

# create connection
rodos = rodospy.RodosConnection( settings )
# list projects available
# filters can be used but they are not required
#projects = rodos.projects_old( )
projects = rodos.projects


# Choose the latest project where model chain is "LSMC"
project = rodos.get_projects(filters={"modelchainname":
                                      "LSMC"})[-1]

# Get LSMC task
task = project.get_tasks({"modelwrappername":"LSMC"})[0]
gamma_dose_rate = task.total_gamma_dose_rate

if __name__=="__main__":
    print ( "Sample data loaded.")
