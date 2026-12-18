/* Isolated WinPE compatibility probe. No target OS disk is connected.
 * Writes only our new marked FAT helper; never partitions or formats.
 * i486, no CRT. Reports native code-integrity flags and clock progress.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
static const char marker[]="WIN7-OVERDRIVE-SWAP-7C795F9B-6FCE-40E2";
static HANDLE loghandle=INVALID_HANDLE_VALUE;
static DWORD len(const char *s){DWORD n=0;while(s[n])n++;return n;}
static void line(const char *s){DWORD n;if(loghandle!=INVALID_HANDLE_VALUE){WriteFile(loghandle,s,len(s),&n,0);WriteFile(loghandle,"\r\n",2,&n,0);FlushFileBuffers(loghandle);}}
static void code(const char *label,DWORD value){char out[128];DWORD n=0;while(label[n]&&n<110){out[n]=label[n];n++;}out[n++]='0';out[n++]='x';for(int s=28;s>=0;s-=4)out[n++]="0123456789ABCDEF"[(value>>s)&15];out[n]=0;line(out);}
static void zero(void *p,DWORD n){BYTE *b=p;while(n--)*b++=0;}
static DWORD pagefile(WCHAR drive){
    WCHAR exe[]=L"X:\\Windows\\System32\\wpeutil.exe";
    WCHAR command[]=L"wpeutil.exe CreatePageFile /path=C:\\ODSWAP.SYS /size=96";
    for(DWORD i=0;command[i];i++)if(command[i]==L'C'&&command[i+1]==L':'){command[i]=drive;break;}
    STARTUPINFOW si;PROCESS_INFORMATION pi;zero(&si,sizeof(si));zero(&pi,sizeof(pi));si.cb=sizeof(si);
    if(!CreateProcessW(exe,command,0,0,FALSE,CREATE_NO_WINDOW,0,0,&si,&pi))return GetLastError();
    CloseHandle(pi.hThread);WaitForSingleObject(pi.hProcess,INFINITE);DWORD result=1;GetExitCodeProcess(pi.hProcess,&result);CloseHandle(pi.hProcess);return result;
}
typedef LONG (WINAPI *NQSI)(ULONG,PVOID,ULONG,PULONG);
void WINAPI entry(void){
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOOPENFILEERRORBOX);
    WCHAR found=0;
    for(int attempt=0;attempt<60&&!found;attempt++){
        DWORD drives=GetLogicalDrives();
        for(WCHAR drive=L'C';drive<=L'Z';drive++){
            if(drive==L'X'||!(drives&(1u<<(drive-L'A'))))continue;
            WCHAR path[]=L"C:\\O7SWAP.TAG";path[0]=drive;
            HANDLE h=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,0,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,0);
            if(h==INVALID_HANDLE_VALUE)continue;
            char b[64];DWORD count=0;BOOL ok=ReadFile(h,b,sizeof(b),&count,0);CloseHandle(h);
            if(!ok||count!=sizeof(marker)-1)continue;
            DWORD i=0;while(i<count&&b[i]==marker[i])i++;if(i!=count)continue;
            if(found&&found!=drive){MessageBoxW(0,L"Duplicate helper marker; probe stopped.",L"OverDrive isolated probe",MB_OK);ExitProcess(2);}found=drive;
        }
        if(!found)Sleep(1000);
    }
    if(!found){MessageBoxW(0,L"No isolated helper volume was found.",L"OverDrive isolated probe",MB_OK);ExitProcess(3);}
    WCHAR path[]=L"C:\\ODPROBE.LOG";path[0]=found;
    loghandle=CreateFileW(path,FILE_APPEND_DATA,FILE_SHARE_READ|FILE_SHARE_WRITE,0,OPEN_ALWAYS,FILE_ATTRIBUTE_NORMAL,0);
    line("OVERDRIVE_WINPE_NO_TESTMODE_PROBE_V1");
    code("ProcessId=",GetCurrentProcessId());code("InitialTickCount=",GetTickCount());
    DWORD result=pagefile(found);code("PagefileExit=",result);
    struct {ULONG Length;ULONG CodeIntegrityOptions;} ci;ci.Length=sizeof(ci);ci.CodeIntegrityOptions=0xffffffff;
    NQSI query=(NQSI)GetProcAddress(GetModuleHandleW(L"ntdll.dll"),"NtQuerySystemInformation");
    LONG status=query?query(103,&ci,sizeof(ci),0):(LONG)0xc0000002;
    code("CodeIntegrityQueryStatus=",(DWORD)status);code("CodeIntegrityOptions=",ci.CodeIntegrityOptions);
    if(status==0)line((ci.CodeIntegrityOptions&2)?"TESTSIGNING_REPORTED_ON":"TESTSIGNING_REPORTED_OFF");
    DWORD start=GetTickCount();for(int i=0;i<4;i++){Sleep(1000);code("TickCountSample=",GetTickCount());}
    BOOL clocks=GetTickCount()!=start;
    line(clocks?"CLOCK_ADVANCED":"CLOCK_DID_NOT_ADVANCE");
    BOOL success=result==0&&status==0&&!(ci.CodeIntegrityOptions&2)&&clocks;
    line(success?"ISOLATED_WINPE_PROBE_PASSED":"ISOLATED_WINPE_PROBE_INCOMPLETE_OR_FAILED");
    MessageBoxW(0,success?L"WinPE started. Native code-integrity query reports Test Signing OFF.\nClock advanced; helper pagefile created.\nNo installed Windows disk is connected.\nLeave this dialog open for inspection.":L"WinPE started, but one probe check failed.\nInspect ODPROBE.LOG on the isolated helper.",L"OverDrive isolated WinPE — no Test Mode",MB_OK|(success?MB_ICONINFORMATION:MB_ICONWARNING));
    for(;;)Sleep(60000);
}
