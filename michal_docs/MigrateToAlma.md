
# Migrating from Scientific Linux (GCC 4.8) to AlmaLinux with GCC 11, ROOT6, and xxHash

This guide explains how to move from an older Scientific Linux environment (with GCC 4.8) to AlmaLinux using GCC 11, a modern ROOT version, and the xxHash library, without requiring sudo privileges. All tools will be installed in the user's home directory.

1. Set up directories for local installations

All software will be installed under $HOME/local:

```csh
mkdir -p $HOME/local/bin $HOME/local/lib $HOME/local/include $HOME/src
```

2. Install GCC 11 locally

AlmaLinux may already have GCC 11.5. If not, you can download and build locally:

```csh
cd $HOME/src
wget https://ftp.gnu.org/gnu/gcc/gcc-11.5.0/gcc-11.5.0.tar.gz

tar -xzf gcc-11.5.0.tar.gz
cd gcc-11.5.0
./configure --prefix=$HOME/local/gcc-11.5 --enable-languages=c,c++ --disable-multilib
make -j$(nproc)
make install
```

Add to .cshrc:

```csh
setenv PATH $HOME/local/gcc-11.5/bin:$PATH
setenv LD_LIBRARY_PATH $HOME/local/gcc-11.5/lib64:$LD_LIBRARY_PATH
```

Reload:

```csh
source ~/.cshrc
gcc --version
```

3. Install a modern CMake locally

```csh
cd $HOME/src
wget https://github.com/Kitware/CMake/releases/download/v3.28.3/cmake-3.28.3-linux-x86_64.tar.gz

tar -xzf cmake-3.28.3-linux-x86_64.tar.gz
mv cmake-3.28.3-linux-x86_64 $HOME/local/cmake-3.28.3
```

Add to .cshrc:

```csh
setenv PATH $HOME/local/cmake-3.28.3/bin:$PATH
```

Reload:

```csh
source ~/.cshrc
cmake --version
```

4. Install ROOT6 locally

```csh
cd $HOME/src
wget https://root.cern/download/root_v6.30.06.Linux-ubuntu22-x86_64-gcc11.tar.gz

tar -xzf root_v6.30.06.Linux-ubuntu22-x86_64-gcc11.tar.gz
mv root-6.30.06 $HOME/local/root
```

Add to .cshrc:

```csh
setenv ROOTSYS $HOME/local/root
setenv PATH $ROOTSYS/bin:$PATH
setenv LD_LIBRARY_PATH $ROOTSYS/lib:$LD_LIBRARY_PATH
setenv MANPATH $ROOTSYS/man:$MANPATH
```

Load ROOT:

```csh
source $ROOTSYS/bin/thisroot.csh
root --version
```

5. Install xxHash locally

```csh
cd $HOME/src
wget https://github.com/Cyan4973/xxHash/archive/refs/tags/v0.8.1.tar.gz
 -O xxHash-0.8.1.tar.gz
tar -xzf xxHash-0.8.1.tar.gz
cd xxHash-0.8.1
```
Compile
```csh
make
```
Copy headers and libraries to local directories
```csh
cp .h $HOME/local/include/
cp libxxhash.a libxxhash.so $HOME/local/lib/
```

Add to .cshrc:

```csh

Local libraries

setenv LD_LIBRARY_PATH $HOME/local/lib:$LD_LIBRARY_PATH
```

6. Configure your CMake project

Example CMakeLists.txt for building your project:

```ini
cmake_minimum_required(VERSION 3.20)
project(upc-reader LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

Include local headers

include_directories($HOME/local/include /star/u/mvranovsk/plots/include /star/u/mvranovsk/star-upcDst/work/include)

Link local libraries

link_directories($HOME/local/lib)

ROOT flags

execute_process(COMMAND root-config --cflags OUTPUT_VARIABLE ROOT_CFLAGS)
string(REPLACE "\n" "" ROOT_CFLAGS "${ROOT_CFLAGS}")
execute_process(COMMAND root-config --libs OUTPUT_VARIABLE ROOT_LIBS)
string(REPLACE "\n" "" ROOT_LIBS "${ROOT_LIBS}")
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} ${ROOT_CFLAGS}")

Source files

set(SRCS
src/Plot.cxx
src/PlotAnaV0.cxx
src/Util.cxx
src/PlotAnaV0Mult.cxx
src/PlotTofEff.cxx
src/PlotTofEffMult.cxx
src/PlotAnaJPsi.cxx
src/PlotGoodRun.cxx
src/PlotEmbeddingJPsi.cxx
src/ProbRetainEvent.cxx
src/FitJPsi.cxx
src/CrossSectionMaker.cxx
src/PlotZeroBias.cxx
src/PlotBemcEfficiency.cxx
)

Library

add_library(upc-reader SHARED ${SRCS})
target_link_libraries(upc-reader ${ROOT_LIBS} xxhash)

Executable

add_executable(PlotsManager src/PlotsManager.cxx)
target_link_libraries(PlotsManager upc-reader ${ROOT_LIBS} xxhash)
```

7. Build your project

```csh
mkdir -p build && cd build
cmake ..
make -j$(nproc)
```

8. Usage Notes

Always source ROOT before running your code:

```csh
source $ROOTSYS/bin/thisroot.csh
```

LD_LIBRARY_PATH must include $HOME/local/lib for xxHash and other local libraries.

This setup ensures you can fully migrate your analysis environment to AlmaLinux with modern compilers and libraries without requiring sudo access.


At the end, your *.cshrc* should look something like:

```csh

-----------------------------
Local GCC 11
-----------------------------

setenv PATH $HOME/local/gcc-11.5/bin:$PATH
setenv LD_LIBRARY_PATH $HOME/local/gcc-11.5/lib64:$LD_LIBRARY_PATH

-----------------------------
Local CMake
-----------------------------

setenv PATH $HOME/local/cmake-3.28.3/bin:$PATH

-----------------------------
Local ROOT 6
-----------------------------

setenv ROOTSYS $HOME/local/root
setenv PATH $ROOTSYS/bin:$PATH
setenv LD_LIBRARY_PATH $ROOTSYS/lib:$LD_LIBRARY_PATH
setenv MANPATH $ROOTSYS/man:$MANPATH

source ROOT environment

if ( -e $ROOTSYS/bin/thisroot.csh ) then
source $ROOTSYS/bin/thisroot.csh
endif

-----------------------------
Local libraries (xxHash)
-----------------------------

setenv LD_LIBRARY_PATH $HOME/local/lib:$LD_LIBRARY_PATH
```