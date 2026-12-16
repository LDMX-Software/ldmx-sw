cmake_minimum_required(VERSION 3.12)

project(
  SimCore
  DESCRIPTION "Core classes needed to run the Simulator."
  LANGUAGES CXX)

setup_library(
  module SimCore
  name Event
  dependencies ROOT::Core HepMC3 HepMC3rootIO
  linkdef include/SimCore/Event/LinkDef.h
)

# include dark brem simulation
add_subdirectory(G4DarkBreM)

# Library of our interactions with G4
setup_library(module SimCore
              name G4User
              dependencies Framework::Configure
                           Framework::Exception
                           Framework::Framework
                           Geant4::Interface
                           SimCore::Event)


# Set the LHE Reading Library
setup_library(module SimCore
              name LHE
              dependencies Framework::Exception
                           Geant4::Interface)

# Set the HepMC Reading Library
setup_library(module SimCore
              name HepMC
              dependencies Framework::Exception
                           Geant4::Interface
                           HepMC3
                           HepMC3rootIO
                           ROOT::RIO
                           ROOT::Tree)

# Setup the biasing operators library
setup_library(module SimCore
              name BiasOperators
              dependencies Geant4::Interface
                           Framework::Configure
                           Framework::Framework
                           G4DarkBreM)

# PN models library needs access to G4User
setup_library(module SimCore
              name PhotoNuclearModels
              dependencies SimCore::G4User)

# Bertini cascade history capture library
setup_library(module SimCore
              name Bertini
              dependencies Geant4::Interface
                           SimCore::Event
                           SimCore::G4User
                           SimCore::PhotoNuclearModels
                           Framework::Configure
                           Framework::Framework)

# Suppress warnings from the hack header
# The #define private protected hack triggers -Wkeyword-macro
target_compile_options(SimCore_Bertini PRIVATE -Wno-keyword-macro)

# Primary Generators library needs G4User, LHE, and HepMC
setup_library(module SimCore
              name Generators
              dependencies DetDescr::DetDescr
                           SimCore::LHE
                           SimCore::HepMC
                           SimCore::G4User
                           SimCore::Event
                           GENIE::GENIE
                           HepMC3)

# Reweight Library
setup_library(module SimCore
              name Reweight
              dependencies Framework::Configure
                           Framework::Framework
                           SimCore::Event
                           GENIE::GENIE
                           HepMC3)

# Sensitive Detectors library
setup_library(module SimCore
              name SDs
              dependencies DetDescr::DetDescr
                           SimCore::Event
                           SimCore::G4User)
# false positive in inlined G4 11 touchable code
set_source_files_properties(src/SimCore/SDs/ScoringPlaneSD.cxx PROPERTIES COMPILE_OPTIONS "-Wno-null-dereference")

setup_library(module SimCore
              name Geo
              dependencies SimCore::G4User
                           DetDescr::DetDescr)

# Setup the library
setup_library(module SimCore
              dependencies ROOT::Physics
                           ROOT::MathMore
                           HepMC3
                           GENIE::GENIE
                           SimCore::G4User
                           SimCore::Geo
                           SimCore::PhotoNuclearModels
                           SimCore::Bertini
                           SimCore::BiasOperators
                           SimCore::Generators
                           SimCore::Reweight
                           SimCore::SDs)

# Set some target properties
set_target_properties(SimCore
                      PROPERTIES CXX_STANDARD 17
                      CXX_STANDARD_REQUIRED YES
                      CXX_EXTENSIONS NO)

setup_python(package_name LDMX/SimCore)

# run all *.py files in test during testing
setup_test(config_dir test)

# add visualization executable
add_executable(g4-vis ${PROJECT_SOURCE_DIR}/app/g4_vis.cxx)
target_link_libraries(g4-vis PRIVATE Geant4::Interface SimCore::SimCore)
install(TARGETS g4-vis DESTINATION ${CMAKE_INSTALL_PREFIX}/bin)
