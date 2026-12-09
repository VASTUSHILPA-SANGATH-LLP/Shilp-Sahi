cmake_minimum_required(VERSION 3.16)

find_package(Python3 REQUIRED COMPONENTS Interpreter)

function(AddGSModuleIncludeFolder target folder)
    target_include_directories(${target} PUBLIC "${folder}")
endfunction()

function(AddGSModuleLinkLibrary target library)
    if(WIN32)
        file(GLOB libs "${library}/Win/*.lib")
        foreach(lib ${libs})
            target_link_libraries(${target} PRIVATE "${lib}")
        endforeach()
    else()
        target_link_libraries(${target} PRIVATE "${library}")
    endif()
endfunction()

set_property(GLOBAL PROPERTY USE_FOLDERS ON)
set(CMAKE_SUPPRESS_REGENERATION 1)
set(CMAKE_CONFIGURATION_TYPES Debug;Release;RelWithDebInfo)

if(WIN32)
    if(NOT CMAKE_GENERATOR_TOOLSET)
        set(CMAKE_GENERATOR_TOOLSET v143)
    endif()
    set(CMAKE_MSVC_RUNTIME_LIBRARY MultiThreadedDLL)
else()
    if(CMAKE_GENERATOR STREQUAL Xcode)
        set(CMAKE_OSX_ARCHITECTURES "$(ARCHS_STANDARD)" CACHE INTERNAL "" FORCE)
        set(CMAKE_XCODE_ATTRIBUTE_ONLY_ACTIVE_ARCH "NO")
    endif()
endif()

set(AC_API_DEVKIT_DIR "" CACHE PATH "Path to Graphisoft Archicad API Development Kit")
set(AC_ADDON_NAME "ShilpSahi" CACHE STRING "Add-On name")
set(AC_ADDON_LANGUAGE "INT" CACHE STRING "Add-On language code")

set(ACAPINC_FILE_LOCATION "${AC_API_DEVKIT_DIR}/Support/Inc/ACAPinc.h")
if(EXISTS "${ACAPINC_FILE_LOCATION}")
    file(READ "${ACAPINC_FILE_LOCATION}" ACAPIncContent)
    string(REGEX MATCHALL "#define[ \t]+ServerMainVers_([0-9][0-9])" VersionList "${ACAPIncContent}")
    set(ARCHICAD_VERSION "${CMAKE_MATCH_1}")
    message(STATUS "Detected Archicad Version: ${ARCHICAD_VERSION}")
else()
    message(FATAL_ERROR "Set -DAC_API_DEVKIT_DIR=<path to AC DevKit> (missing ${ACAPINC_FILE_LOCATION})")
endif()

if(WIN32)
    add_definitions(-DUNICODE -D_UNICODE -D_ITERATOR_DEBUG_LEVEL=0 -DGS_WIN)
else()
    add_definitions(-Dmacintosh=1 -DGS_MAC)
    add_compile_options($<$<COMPILE_LANGUAGE:CXX>:-include> $<$<COMPILE_LANGUAGE:CXX>:unordered_set>)
endif()
add_definitions(-DACExtension -DAC_MAJOR_VERSION=${ARCHICAD_VERSION})

project("${AC_ADDON_NAME}_AC${ARCHICAD_VERSION}")

set(ResourceObjectsDir "${CMAKE_BINARY_DIR}/ResourceObjects")
get_filename_component(AddOnSourcesFolderAbsolute "${CMAKE_CURRENT_LIST_DIR}/Src" ABSOLUTE)
get_filename_component(AddOnResourcesFolderAbsolute "${CMAKE_CURRENT_LIST_DIR}" ABSOLUTE)
get_filename_component(APIDevKitToolsFolderAbsolute "${AC_API_DEVKIT_DIR}/Support/Tools" ABSOLUTE)

if(WIN32)
    file(GLOB AddOnResourceFiles
        "${CMAKE_CURRENT_LIST_DIR}/RFIX/*.grc"
        "${CMAKE_CURRENT_LIST_DIR}/RFIX.win/*.rc2"
    )
    add_custom_command(
        OUTPUT "${ResourceObjectsDir}/AddOnResources.stamp"
        DEPENDS ${AddOnResourceFiles}
        COMMENT "Compiling Archicad resources..."
        COMMAND ${CMAKE_COMMAND} -E make_directory "${ResourceObjectsDir}"
        COMMAND ${Python3_EXECUTABLE} "${APIDevKitToolsFolderAbsolute}/CompileResources.py"
            "${AC_ADDON_LANGUAGE}"
            "${AC_API_DEVKIT_DIR}"
            "${AddOnSourcesFolderAbsolute}"
            "${AddOnResourcesFolderAbsolute}"
            "${ResourceObjectsDir}"
            "${ResourceObjectsDir}/${PROJECT_NAME}.res"
        COMMAND ${CMAKE_COMMAND} -E touch "${ResourceObjectsDir}/AddOnResources.stamp"
    )
else()
    file(GLOB AddOnResourceFiles
        "${CMAKE_CURRENT_LIST_DIR}/RFIX/*.grc"
    )
    add_custom_command(
        OUTPUT "${ResourceObjectsDir}/AddOnResources.stamp"
        DEPENDS ${AddOnResourceFiles}
        COMMENT "Compiling Archicad resources..."
        COMMAND ${CMAKE_COMMAND} -E make_directory "${ResourceObjectsDir}"
        COMMAND ${Python3_EXECUTABLE} "${APIDevKitToolsFolderAbsolute}/CompileResources.py"
            "${AC_ADDON_LANGUAGE}"
            "${AC_API_DEVKIT_DIR}"
            "${AddOnSourcesFolderAbsolute}"
            "${AddOnResourcesFolderAbsolute}"
            "${ResourceObjectsDir}"
            "${CMAKE_BINARY_DIR}/$<CONFIG>/${PROJECT_NAME}.bundle/Contents/Resources"
        COMMAND ${CMAKE_COMMAND} -E touch "${ResourceObjectsDir}/AddOnResources.stamp"
    )
endif()

add_custom_target(AddOnResources ALL DEPENDS "${ResourceObjectsDir}/AddOnResources.stamp")

set(AddOnSources
    Src/AddOnMain.cpp
    Src/Palette.hpp
    Src/Palette.cpp
    Src/BimExtractor.hpp
    Src/BimGeometry.hpp
    Src/BimGeometry.cpp
    Src/BimExtractor.cpp
    Src/ArchicadActions.hpp
    Src/ArchicadActions.cpp
    Src/PdfRenderer.hpp
    Src/PdfRenderer.cpp
)

if(WIN32)
    add_library(${PROJECT_NAME} SHARED ${AddOnSources})
    set_target_properties(${PROJECT_NAME} PROPERTIES SUFFIX ".apx")
    target_compile_options(${PROJECT_NAME} PUBLIC /W3 /wd4996 /Zc:wchar_t-)
    target_link_options(${PROJECT_NAME} PUBLIC
        "${ResourceObjectsDir}/${PROJECT_NAME}.res"
        /export:GetExportedFuncAddrs,@1
        /export:SetImportedFuncAddrs,@2
    )
else()
    add_library(${PROJECT_NAME} MODULE ${AddOnSources})
    set_target_properties(${PROJECT_NAME} PROPERTIES
        BUNDLE TRUE
        BUNDLE_EXTENSION "bundle"
        MACOSX_BUNDLE_INFO_PLIST "${CMAKE_CURRENT_LIST_DIR}/RFIX.mac/Info.plist.in"
    )
    add_custom_command(TARGET ${PROJECT_NAME} POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different "${AC_API_DEVKIT_DIR}/Support/Inc/PkgInfo" "$<TARGET_BUNDLE_CONTENT_DIR:${PROJECT_NAME}>/PkgInfo"
        COMMENT "Copying Archicad DevKit PkgInfo"
    )
    target_compile_options(${PROJECT_NAME} PUBLIC -Wall -fvisibility=hidden -Wno-multichar -Wno-unknown-pragmas)
endif()

add_dependencies(${PROJECT_NAME} AddOnResources)
target_compile_features(${PROJECT_NAME} PUBLIC cxx_std_20)
target_compile_definitions(${PROJECT_NAME} PRIVATE AC_VERSION=${ARCHICAD_VERSION})

target_include_directories(${PROJECT_NAME} PRIVATE
    "${CMAKE_CURRENT_LIST_DIR}/Src"
    "${CMAKE_CURRENT_LIST_DIR}/../core/include"
    "${AC_API_DEVKIT_DIR}/Support/Inc"
)

get_filename_component(APIDevKitModulesDir "${AC_API_DEVKIT_DIR}/Support/Modules" ABSOLUTE)
file(GLOB GSIncludeFolders "${APIDevKitModulesDir}/*")
foreach(includeFolder ${GSIncludeFolders})
    AddGSModuleIncludeFolder(${PROJECT_NAME} "${includeFolder}")
endforeach()

if(WIN32)
    file(GLOB ACAP_STAT_LIBS "${AC_API_DEVKIT_DIR}/Support/Lib/*/ACAP_STAT.lib" "${AC_API_DEVKIT_DIR}/Support/Lib/ACAP_STAT.lib")
    target_link_libraries(${PROJECT_NAME} PRIVATE ${ACAP_STAT_LIBS})
    file(GLOB GSLinkLibFolders "${APIDevKitModulesDir}/*")
    foreach(linkLibFolder ${GSLinkLibFolders})
        AddGSModuleLinkLibrary(${PROJECT_NAME} "${linkLibFolder}")
    endforeach()
    target_link_libraries(${PROJECT_NAME} PRIVATE
        "${CMAKE_CURRENT_LIST_DIR}/../core/target/release/shilp_sahi_core.lib"
        ws2_32 userenv bcrypt ntdll windowsapp
    )
else()
    find_library(CocoaFramework Cocoa)
    target_link_libraries(${PROJECT_NAME} PRIVATE
        "${AC_API_DEVKIT_DIR}/Support/Lib/libACAP_STAT.a"
        ${CocoaFramework}
    )
    get_filename_component(APIDevKitLinkLibDir "${AC_API_DEVKIT_DIR}/Support/Frameworks" ABSOLUTE)
    file(GLOB GSLinkLibFolders "${APIDevKitLinkLibDir}/*")
    foreach(linkLibFolder ${GSLinkLibFolders})
        AddGSModuleLinkLibrary(${PROJECT_NAME} "${linkLibFolder}")
    endforeach()
    target_link_libraries(${PROJECT_NAME} PRIVATE
        "${CMAKE_CURRENT_LIST_DIR}/../core/target/release/libshilp_sahi_core.a"
    )
endif()

get_filename_component(new_hpp "${APIDevKitModulesDir}/GSRoot/GSNew.hpp" REALPATH)
get_filename_component(malloc_hpp "${APIDevKitModulesDir}/GSRoot/GSMalloc.hpp" REALPATH)
if(CMAKE_CXX_COMPILER_ID STREQUAL "MSVC")
    target_compile_options(${PROJECT_NAME} PRIVATE
        "SHELL:/FI \"${new_hpp}\""
        "SHELL:/FI \"${malloc_hpp}\""
    )
elseif(CMAKE_CXX_COMPILER_ID MATCHES "Clang$")
    target_compile_options(${PROJECT_NAME} PRIVATE
        "SHELL:-include \"${new_hpp}\""
        "SHELL:-include \"${malloc_hpp}\""
    )
endif()

# All frontend/ and data/rules + data/tables assets are embedded inside shilp_sahi_core.lib
