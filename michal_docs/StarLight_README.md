## StarLight overview

- cross section for J/Psi(1S) to e+e- pair \sigma = 9.7 pb. 

- cross section for photon-photon to e+e- pair \sigma = 5.142 nb. The corresponding file with the generated sample is GammaGammaToEE.out

- cross section for Psi(2S) to e+e- pair \sigma = 4.2 pb. 



- In case of loosing slight.in:
<pre><code>
BEAM_1_Z = 1   #Z of projectile
BEAM_1_A = 1   #A of projectile
BEAM_2_Z = 1    #Z of target
BEAM_2_A = 1   #A of target
BEAM_1_GAMMA = 271.635 # from https://www.rhichome.bnl.gov/RHIC/Runs/index.html#Run-17
BEAM_2_GAMMA = 271.635 
W_MAX = -1   #Max value of w
W_MIN = -1    #Min value of w
W_N_BINS = 50    #Bins i w
RAP_MAX = 9.    #max y
RAP_N_BINS = 180    #Bins i y
CUT_PT = 0 #Cut in pT? 0 = (no, 1 = yes)
PT_MIN = 1.0 #Minimum pT in GeV
PT_MAX = 3.0 #Maximum pT in GeV
CUT_ETA = 1 #Cut in pseudorapidity? (0 = no, 1 = yes)
ETA_MIN = -1. #Minimum pseudorapidity
ETA_MAX = 1. #Maximum pseudorapidity
PROD_MODE = 2     #gg or gP switch (1 = 2-photon, 2 = coherent vector meson (narrow), 3 = coherent vector meson (wide), 4 = incoherent vector meson)
N_EVENTS = 10000   #Number of events
PROD_PID = 11   #Channel of interest
RND_SEED = 5572323 #Random number seed
OUTPUT_FORMAT = 2     #Form of the output
INTERFERENCE = 0     #Interference (0 = off, 1 = on)
</code></pre>