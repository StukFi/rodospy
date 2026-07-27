from example import *

# extract gamma dose rates as single file 
# containing all timesteps
time_values = gamma_dose_rate.times()
print ( "Temporarily files are store at: " + gamma_dose_rate.get_filepath() )
print ( "GPKG file is: " + gamma_dose_rate.gpkg_file() )
print ( "SLD file is: " + gamma_dose_rate.sld_file() )
print ( "Save file as: " + gamma_dose_rate.save_as_gpkg_file("gamma_dose_rate") )
print ( "Save SLD file as: " + gamma_dose_rate.save_sld_as(output_dir="gamma_dose_rate", file_prefix="doserate", layer_name="view") )
