#include <iostream>
#include <windows.h>
#include "SharedMemoryLMU.hpp"
#include <string>

using namespace std;

string escapeJSON(const string s){
    string res;
    for(char c : s){
        if (c == '"') res += "\\\"";     
        else if (c == '\\') res += "\\\\"; 
        else if (c >= '\x00' && c <= '\x1f') continue; 
        else res += c;
    }
    return res;
}

void ProcSharedMem(const SharedMemoryObjectOut& mem){
    if(mem.generic.events[SME_UPDATE_TELEMETRY] && mem.telemetry.playerHasVehicle){
        uint8_t pIdx = mem.telemetry.playerVehicleIdx;
        const TelemInfoV01& playerTelemetry = mem.telemetry.telemInfo[pIdx];
        const VehicleScoringInfoV01& playerScoring = mem.scoring.scoringInfo.mVehicle[pIdx];
        const ScoringInfoV01& scoringInfo = mem.scoring.scoringInfo;
        
        double rpm = playerTelemetry.mEngineRPM;
        long gear = playerTelemetry.mGear;
        double throttle = playerTelemetry.mFilteredThrottle;
        double brake = playerTelemetry.mFilteredBrake;
        double steering = playerTelemetry.mFilteredSteering;

        double speedKmh = sqrt(pow(playerTelemetry.mLocalVel.x, 2) + 
                               pow(playerTelemetry.mLocalVel.y, 2) + 
                               pow(playerTelemetry.mLocalVel.z, 2)) * 3.6;
        
        const TelemWheelV01& frontLeft = playerTelemetry.mWheel[0];
        const TelemWheelV01& frontRight = playerTelemetry.mWheel[1];
        const TelemWheelV01& rearLeft = playerTelemetry.mWheel[2];
        const TelemWheelV01& rearRight = playerTelemetry.mWheel[3];


        double tempFrontLeftCelsius = frontLeft.mTemperature[1] - 273.15;
        double tempFrontRightCelsius = frontRight.mTemperature[1] - 273.15;
        double tempRearLeftCelsius = rearLeft.mTemperature[1] - 273.15;
        double tempRearRightCelsius = rearRight.mTemperature[1] - 273.15;

        string driversName = escapeJSON(playerScoring.mDriverName);

        //Race Info
        long lapNumber = playerTelemetry.mLapNumber; 
        double fuel = playerTelemetry.mFuel; // amount of fuel (liters)
        string trackName = escapeJSON(scoringInfo.mTrackName);

        //Damage Info
        double lastImpact = playerTelemetry.mLastImpactET;

        //Scoring Info
        signed char carFinishStatus = playerScoring.mFinishStatus; // 0=none, 1=finished, 2=dnf, 3=dq
        double bestS1 = playerScoring.mBestSector1;
        double bestS2 = playerScoring.mBestSector2;
        double bestLap = playerScoring.mBestLapTime;
        double lastS1 = playerScoring.mLastSector1;
        double lastS2 = playerScoring.mLastSector2;
        double lastLapTime = playerScoring.mLastLapTime;
        double curS1 = playerScoring.mCurSector1;
        double curS2 = playerScoring.mCurSector2;
        
        unsigned char place = playerScoring.mPlace;
        double timeBehindNext = playerScoring.mTimeBehindNext;
        double timeBehindLeader = playerScoring.mTimeBehindLeader;


          // Game phases:
            // 0 Before session has begun
            // 1 Reconnaissance laps (race only)
            // 2 Grid walk-through (race only)
            // 3 Formation lap (race only)
            // 4 Starting-light countdown has begun (race only)
            // 5 Green flag
            // 6 Full course yellow / safety car
            // 7 Session stopped
            // 8 Session over
            // 9 Paused (tag.2015.09.14 - this is new, and indicates that this is a heartbeat call to the plugin)
        unsigned char racePhase = playerScoring.mIndividualPhase;

        unsigned char pitState = playerScoring.mPitState; // 0=none, 1=request, 2=entering, 3=stopped, 4=exiting
        
        long qualy = playerScoring.mQualification; // position in qualy?
        
        double estimatedLapTime = playerScoring.mEstimatedLapTime;

        unsigned char flagShown = playerScoring.mFlag; //primary flag being shown to vehicle (currently only 0=green or 6=blue)

        float bestLapS1 = playerScoring.mBestLapSector1;
        float bestLapS2 = playerScoring.mBestLapSector2;

        //Weather Info
        double darkCloud = scoringInfo.mDarkCloud; // cloud darkness? 0.0-1.0
        double raining = scoringInfo.mRaining; // raining severity 0.0-1
        double ambientTemp = scoringInfo.mAmbientTemp; // temperature (Celsius)
        double trackTemp = scoringInfo.mTrackTemp; // temperature (Celsius)

        //Sectors Info
        signed char sectorFlag[3] = {scoringInfo.mSectorFlag[0], scoringInfo.mSectorFlag[1], scoringInfo.mSectorFlag[2]}; // whether there are any local yellows at the moment in each sector
        unsigned char countLapFlag = playerScoring.mCountLapFlag; // 0 = do not count lap or time, 1 = count lap but not time, 2 = count lap and time


        std::cout << "{"
          << "\"driverName\":\"" << driversName << "\""
          << ",\"gear\":" << gear 
          << ",\"throttle\":" << throttle
          << ",\"brake\":" << brake
          << ",\"steering\":" << steering
          << ",\"rpm\":" << (int)rpm 
          << ",\"speedKmh\":" << (int)speedKmh 
          << ",\"track\":\"" << trackName << "\""
          << ",\"lapNumber\":" << lapNumber
          << ",\"fuel\":" << fuel
          << ",\"lastImpactET\":" << lastImpact
          << ",\"carFinishStatus\":" << (int)carFinishStatus
          << ",\"bestS1\":" << bestS1
          << ",\"bestS2\":" << bestS2
          << ",\"lastS1\":" << lastS1
          << ",\"lastS2\":" << lastS2
          << ",\"curS1\":" << curS1
          << ",\"curS2\":" << curS2
          << ",\"place\":" << (int)place
          << ",\"timeBehindNext\":" << timeBehindNext
          << ",\"timeBehindLeader\":" << timeBehindLeader
          << ",\"racePhase\":" << (int)racePhase
          << ",\"flagShown\":" << (int)flagShown
          << ",\"pitState\":" << (int)pitState
          << ",\"qualy\":" << (int)qualy    
          << ",\"estimatedLapTime\":" << estimatedLapTime
          << ",\"bestLapS1\":" << bestLapS1
          << ",\"bestLapS2\":" << bestLapS2
          << ",\"raining\":" << raining
          << ",\"ambientTemp\":" << ambientTemp
          << ",\"darkCloud\":" << darkCloud
          << ",\"trackTemp\":" << trackTemp
          << ",\"lastLapTime\":" << lastLapTime
          << ",\"bestLap\":" << bestLap
          << ",\"place\":" << (int)place
          << ",\"sectorFlags\":[" << (int)sectorFlag[0] << "," << (int)sectorFlag[1] << "," << (int)sectorFlag[2] << "]"
          << ",\"lastImpactMagnitude\":" << (lastImpact > 0 ? playerTelemetry.mLastImpactMagnitude : 0)
          << ",\"countLapFlag\":" << (int)countLapFlag
          << ",\"lastImpactPos\":{"
              << "\"x\":" << (lastImpact > 0 ? playerTelemetry.mLastImpactPos.x : 0) << ","
              << "\"y\":" << (lastImpact > 0 ? playerTelemetry.mLastImpactPos.y : 0) << ","
              << "\"z\":" << (lastImpact > 0 ? playerTelemetry.mLastImpactPos.z : 0)
          << "}"
          << ",\"tires\":[" 
              << tempFrontLeftCelsius << "," 
              << tempFrontRightCelsius << "," 
              << tempRearLeftCelsius << "," 
              << tempRearRightCelsius 
          << "]"
          << "}" << std::endl;
    }
}

int main(int argc, char* argv[])
{
    int retVal = 0;
    if (argc < 2) {
        std::cerr << "Usage: child.exe <LMU-pid>\n";
        return 1;
    }
    // Get the LMU Handle
    DWORD parentPid = 0;
    try {
        parentPid = static_cast<DWORD>(std::stoul(argv[1]));
    }
    catch (...) {
        std::cerr << "Invalid parent PID argument.\n";
        return 1;
    }
    auto smLock = SharedMemoryLock::MakeSharedMemoryLock();
    if (!smLock.has_value()) {
        std::cerr << "Cannot initialize SharedMemoryLock.\n";
        return 1;
    }
    static SharedMemoryObjectOut copiedMem;
    // Try to open a handle to the parent process with SYNCHRONIZE right.
    // SYNCHRONIZE is enough to wait on the process handle for exit.
    HANDLE hParent = OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, parentPid);
    HANDLE hEvent = OpenEventA(SYNCHRONIZE, FALSE, "LMU_Data_Event");
    HANDLE hMapFile = OpenFileMappingA(FILE_MAP_READ, FALSE, LMU_SHARED_MEMORY_FILE);
    if (hParent && hEvent && hMapFile) {
        if (SharedMemoryLayout* pBuf = (SharedMemoryLayout*)MapViewOfFile(hMapFile, FILE_MAP_READ, 0, 0, sizeof(SharedMemoryLayout))) {
            HANDLE objectHandlesArray[2] = { hParent, hEvent };
            for (DWORD waitObject = WaitForMultipleObjects(2, objectHandlesArray, FALSE, INFINITE); waitObject != WAIT_OBJECT_0; waitObject = WaitForMultipleObjects(2, objectHandlesArray, FALSE, INFINITE)) {
                if (waitObject == WAIT_OBJECT_0 + 1) {
                    smLock->Lock();
                    CopySharedMemoryObj(copiedMem, pBuf->data);
                    smLock->Unlock();
                    ProcSharedMem(copiedMem);
                }
                else {
                    std::cerr << "Wait failed: " << GetLastError() << "\n";
                    break;
                }
            }
            UnmapViewOfFile(pBuf);
        }
        else {
            std::cerr << "Could not map view of file. Error: " << GetLastError() << std::endl;
            retVal = 1;
        }
    }
    else {
        std::cerr << "Something went wrong durin initialization. Error: " << GetLastError() << std::endl;
        retVal = 1;
    }
    if (hMapFile)
        CloseHandle(hMapFile);
    if (hEvent)
        CloseHandle(hEvent);
    if (hParent)
        CloseHandle(hParent);

    return retVal;
}