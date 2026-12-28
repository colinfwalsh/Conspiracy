cmake_minimum_required(VERSION 3.21)
project(conspiracy LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(Qt6 REQUIRED COMPONENTS Core Gui Network Qml Quick QuickControls2 DBus Test)

# Everything but main.cpp, shared by the app and the tests, so each source
# compiles once and a new file in src/ needs no line here.
file(GLOB conspiracy_sources CONFIGURE_DEPENDS src/*.cpp src/*.h)
list(REMOVE_ITEM conspiracy_sources ${CMAKE_SOURCE_DIR}/src/main.cpp)
add_library(conspiracy_core STATIC ${conspiracy_sources})
target_include_directories(conspiracy_core PUBLIC src)
target_link_libraries(conspiracy_core PUBLIC
  Qt6::Core Qt6::Gui Qt6::Network Qt6::Qml Qt6::Quick Qt6::QuickControls2 Qt6::DBus)
target_compile_options(conspiracy_core PUBLIC -Wall -Wextra)

find_program(BLOOD blood HINTS "$ENV{HOME}/.blood/bin" REQUIRED)
find_library(VTERM vterm REQUIRED)
target_link_libraries(conspiracy_core PUBLIC ${VTERM} util)
file(GLOB blood_sources CONFIGURE_DEPENDS core/src/*.blood)
add_custom_command(OUTPUT ${CMAKE_BINARY_DIR}/conspire
  COMMAND ${BLOOD} build --release -o ${CMAKE_BINARY_DIR}/conspire
  DEPENDS core/package.blood ${blood_sources}
  WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}/core VERBATIM)
add_custom_target(orchestrator ALL DEPENDS ${CMAKE_BINARY_DIR}/conspire)
foreach(asset classify.py handoff.py signals.py tmux.conf)
  configure_file(support/${asset} support/${asset} COPYONLY)
endforeach()
configure_file(bin/setup-laya support/setup-laya COPYONLY)

add_executable(conspiracy-ui src/main.cpp src/resources.qrc)
target_link_libraries(conspiracy-ui PRIVATE conspiracy_core)

# The tests load the real Main.qml, so they carry the resources too.
enable_testing()
add_executable(conspiracy_tests tests/conspiracy_tests.cpp src/resources.qrc)
target_link_libraries(conspiracy_tests PRIVATE conspiracy_core Qt6::Test)
add_test(NAME conspiracy_tests COMMAND conspiracy_tests)
set_tests_properties(conspiracy_tests PROPERTIES ENVIRONMENT QT_QPA_PLATFORM=offscreen)

# `cmake --install build --prefix ~/.local` puts the app in the launcher
# before it is packaged; a package installs the same files under /usr.
include(GNUInstallDirs)
install(TARGETS conspiracy-ui RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(FILES share/conspiracy.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)
install(FILES share/conspiracy.svg DESTINATION ${CMAKE_INSTALL_DATADIR}/icons/hicolor/scalable/apps)
install(FILES LICENSE DESTINATION ${CMAKE_INSTALL_DATADIR}/licenses/conspiracy)

install(PROGRAMS ${CMAKE_BINARY_DIR}/conspire DESTINATION ${CMAKE_INSTALL_BINDIR})
install(DIRECTORY ${CMAKE_BINARY_DIR}/support/ DESTINATION lib/conspiracy USE_SOURCE_PERMISSIONS
        PATTERN "__pycache__" EXCLUDE)
add_test(NAME blood COMMAND ${BLOOD} test WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}/core)
configure_file(skills/conspiracy-orchestration/SKILL.md support/skill/SKILL.md COPYONLY)
configure_file(skills/conspiracy-orchestration/agents/openai.yaml support/skill/agents/openai.yaml COPYONLY)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
add_test(NAME sessions COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/test_cli.py ${CMAKE_BINARY_DIR}/conspire -v)
