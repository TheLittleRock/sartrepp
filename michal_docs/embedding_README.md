# How to EMBEDDING

These are some codes and a guide on how to create ones own embedding of MC sample. In my case, I generated my sample of data using Starlight but I guess it could be done with a different one. For embedding, one needs a list of raw zerobias data (.daq), and after each list, there is the number of events in that specific root file. For Run17, there is a list *slight14e1x3/daqlist_embedding.txt*. 

Once the list is created, one needs to change directory to *slight14e1x3/*. For testing, one needs to set *ntot* number of events to 10, change in *bfc_daq_fzd.C* line from 

```cpp
Chain->EventLoop(__NEVT__, treeMk);
```
to line

```cpp
Chain->EventLoop(10, treeMk);
```
or however many events one wants to test. Then, to run locally use

```bash
starver pro
starsim -w 0 -b StarSim.kumac starlight.tx output 10 y2017a 
root4star bfc_daq_fzd.C\(\"/path/to/a/zerobias_file.root\"\)
```


For submitting the embedding, one needs *SubmitEmb.sh* which needs to be editted (paths, directories and number of events). For submitting, there is scheduler.xml. For some reason, I have only been able to submit it on SL7 and not the new Alma9, so one still needs to have in their home directory in *.login* and *.cshrc* the line below

```bash
setenv GROUP_DIR /afs/rhic.bnl.gov/star/group
```

The settings of *bfc_daq_fzd.C* is very important, especially settings in --chain3Opt--. The settings which are there at this point work fine, if one wants to add some, one needs to do it very carefully. Submit the embedding with 

```bash
./SubmitEmb.sh embedding_name
```

which will create a directory in *top* and once the running is done, the output with logs will be saved there. Once all jobs are finished, create a list of output files with the line below

```bash
ls /top/embedding_name/*/out/*.root >embedding_MuDst.list
```
To create *star-upcDst* format, one needs to utilize *RunFilterMaker.C*. Everything for creating upcDst from MuDst is done in *scheduler/* directory. There are some examples by default, for my running I used config_embedding.in which is in the home directory of this repo. 