/* One-purpose, offline WinPE maintenance. No login/registry/security-policy edits.
   Original and replacement PE files are embedded and compared byte for byte. */
#define UNICODE
#define _UNICODE
#include <windows.h>
#include "work/winlogon-integration/repair-payloads.h"

static HANDLE serial = INVALID_HANDLE_VALUE, logfile = INVALID_HANDLE_VALUE, external_log = INVALID_HANDLE_VALUE;
static BYTE buffer[sizeof(replacement_payload)];
static const WCHAR suffix0[] = L"\\Windows\\System32\\winlogon.exe";
static const WCHAR suffix1[] = L"\\Windows\\winsxs\\x86_microsoft-windows-winlogon_31bf3856ad364e35_6.1.7601.17514_none_71ca6b0233339500\\winlogon.exe";
static void logline(const char *text) {
    DWORD n=0, count=0; while(text[count])count++;
    if(serial!=INVALID_HANDLE_VALUE)WriteFile(serial,text,count,&n,0);
    if(external_log!=INVALID_HANDLE_VALUE){WriteFile(external_log,text,count,&n,0);FlushFileBuffers(external_log);}
    if(logfile!=INVALID_HANDLE_VALUE){WriteFile(logfile,text,count,&n,0);FlushFileBuffers(logfile);}
}
static BOOL equal(const BYTE *a,const BYTE *b,DWORD count){DWORD i;for(i=0;i<count;i++)if(a[i]!=b[i])return FALSE;return TRUE;}
static void path_for(WCHAR *path,WCHAR drive,const WCHAR *suffix){DWORD i=0;path[0]=drive;path[1]=L':';do{path[2+i]=suffix[i];}while(suffix[i++]);}
static BOOL privilege(const WCHAR *name){
    HANDLE token;TOKEN_PRIVILEGES p;BOOL ok;
    if(!OpenProcessToken(GetCurrentProcess(),TOKEN_ADJUST_PRIVILEGES|TOKEN_QUERY,&token))return FALSE;
    p.PrivilegeCount=1;p.Privileges[0].Attributes=SE_PRIVILEGE_ENABLED;
    if(!LookupPrivilegeValueW(0,name,&p.Privileges[0].Luid)){CloseHandle(token);return FALSE;}
    SetLastError(0);ok=AdjustTokenPrivileges(token,FALSE,&p,0,0,0)&&GetLastError()==0;CloseHandle(token);return ok;
}
static BOOL contents(HANDLE file,const BYTE *expected,DWORD size){
    LARGE_INTEGER length,zero;DWORD n;zero.QuadPart=0;
    if(!GetFileSizeEx(file,&length)||length.QuadPart!=size||!SetFilePointerEx(file,zero,0,FILE_BEGIN))return FALSE;
    return ReadFile(file,buffer,size,&n,0)&&n==size&&equal(buffer,expected,size);
}
static BOOL put(HANDLE file,const BYTE *data,DWORD size){
    LARGE_INTEGER zero;DWORD n;zero.QuadPart=0;
    return SetFilePointerEx(file,zero,0,FILE_BEGIN)&&WriteFile(file,data,size,&n,0)&&n==size&&SetEndOfFile(file)&&FlushFileBuffers(file);
}
static BOOL inspect(const WCHAR *path,BY_HANDLE_FILE_INFORMATION *info,BOOL *already){
    HANDLE file=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,FILE_FLAG_BACKUP_SEMANTICS,0);BOOL ok;
    if(file==INVALID_HANDLE_VALUE)return FALSE;
    *already=contents(file,replacement_payload,sizeof(replacement_payload));
    ok=(*already||contents(file,original_payload,sizeof(original_payload)))&&GetFileInformationByHandle(file,info);
    CloseHandle(file);return ok;
}
static BOOL same_file(const BY_HANDLE_FILE_INFORMATION *a,const BY_HANDLE_FILE_INFORMATION *b){
    return a->dwVolumeSerialNumber==b->dwVolumeSerialNumber&&a->nFileIndexHigh==b->nFileIndexHigh&&a->nFileIndexLow==b->nFileIndexLow&&a->nNumberOfLinks==2&&b->nNumberOfLinks==2;
}
static void shutdown_pe(void){
    STARTUPINFOW startup;PROCESS_INFORMATION process;BYTE *p=(BYTE*)&startup;DWORD i;
    WCHAR command[]=L"X:\\Windows\\System32\\wpeutil.exe shutdown";
    for(i=0;i<sizeof(startup);i++)p[i]=0;
    startup.cb=sizeof(startup);
    logline("REQUEST_NATIVE_WINPE_SHUTDOWN\r\n");
    if(logfile!=INVALID_HANDLE_VALUE){FlushFileBuffers(logfile);CloseHandle(logfile);logfile=INVALID_HANDLE_VALUE;}
    if(external_log!=INVALID_HANDLE_VALUE){FlushFileBuffers(external_log);CloseHandle(external_log);external_log=INVALID_HANDLE_VALUE;}
    if(CreateProcessW(0,command,0,0,FALSE,CREATE_NO_WINDOW,0,0,&startup,&process)){
        CloseHandle(process.hThread);WaitForSingleObject(process.hProcess,120000);CloseHandle(process.hProcess);
    }
    privilege(SE_SHUTDOWN_NAME);ExitWindowsEx(EWX_SHUTDOWN|EWX_FORCEIFHUNG,0);
    for(;;)Sleep(1000);
}
void WINAPI entry(void){
    WCHAR target=0,drive,path0[240],path1[240],logpath[240];DWORD attempt,matches=0;
    BY_HANDLE_FILE_INFORMATION a,b,after;BOOL already0=FALSE,already1=FALSE;HANDLE file;
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    serial=CreateFileW(L"\\\\.\\COM1",GENERIC_WRITE,0,0,OPEN_EXISTING,0,0);
    for(attempt=0;attempt<30&&external_log==INVALID_HANDLE_VALUE;attempt++){
        for(drive=L'C';drive<=L'Z';drive++){
            HANDLE marker;BYTE tag[64];DWORD n;static const char expected_tag[]="OVERDRIVE-WINLOGON-MAINTENANCE-V1";
            path_for(logpath,drive,L"\\ODWLOG.TAG");
            marker=CreateFileW(logpath,GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,0,0);
            if(marker==INVALID_HANDLE_VALUE)continue;
            n=0;ReadFile(marker,tag,sizeof(expected_tag)-1,&n,0);CloseHandle(marker);
            if(n==sizeof(expected_tag)-1&&equal(tag,(const BYTE*)expected_tag,n)){
                path_for(logpath,drive,L"\\ODWL.LOG");
                external_log=CreateFileW(logpath,GENERIC_WRITE,FILE_SHARE_READ,0,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,0);
                break;
            }
        }
        if(external_log==INVALID_HANDLE_VALUE)Sleep(1000);
    }
    if(external_log==INVALID_HANDLE_VALUE){logline("FAIL_EXTERNAL_LOG_NOT_AVAILABLE\r\n");shutdown_pe();}
    logline("OVERDRIVE_WINLOGON_OFFLINE_REPAIR_V1\r\n");
    if(!privilege(SE_BACKUP_NAME)||!privilege(SE_RESTORE_NAME)){
        logline("FAIL_BACKUP_RESTORE_PRIVILEGE\r\n");shutdown_pe();
    }
    for(attempt=0;attempt<120;attempt++){
        matches=0;
        for(drive=L'C';drive<=L'Z';drive++){
            if(drive==L'X')continue;
            path_for(path0,drive,suffix0);path_for(path1,drive,suffix1);
            if(inspect(path0,&a,&already0)&&inspect(path1,&b,&already1)&&same_file(&a,&b)&&already0==already1){target=drive;matches++;}
        }
        if(matches)break;Sleep(1000);
    }
    if(matches!=1){logline("FAIL_TARGET_NOT_UNIQUE_OR_NOT_FOUND\r\n");shutdown_pe();}
    path_for(path0,target,suffix0);path_for(path1,target,suffix1);
    path_for(logpath,target,L"\\Windows\\Temp\\ODWL20261021.LOG");
    logfile=CreateFileW(logpath,GENERIC_WRITE,FILE_SHARE_READ,0,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,0);
    if(logfile==INVALID_HANDLE_VALUE){logline("FAIL_PRESERVE_EXISTING_LOG_OR_LOG_CREATE\r\n");shutdown_pe();}
    logline("TARGET_IDENTIFIED_EXACT_PAYLOAD_AND_TWO_HARD_LINKS\r\n");
    if(!inspect(path0,&a,&already0)||!inspect(path1,&b,&already1)||!same_file(&a,&b)||already0!=already1){logline("FAIL_PREFLIGHT_CHANGED\r\n");shutdown_pe();}
    if(already0){logline("SUCCESS_ALREADY_PATCHED\r\n");shutdown_pe();}
    file=CreateFileW(path0,GENERIC_READ|GENERIC_WRITE,0,0,OPEN_EXISTING,FILE_FLAG_BACKUP_SEMANTICS,0);
    if(file==INVALID_HANDLE_VALUE){logline("FAIL_WRITE_OPEN\r\n");shutdown_pe();}
    if(!contents(file,original_payload,sizeof(original_payload))){CloseHandle(file);logline("FAIL_ORIGINAL_CHANGED\r\n");shutdown_pe();}
    logline("WRITE_PENDING\r\n");
    if(!put(file,replacement_payload,sizeof(replacement_payload))||!contents(file,replacement_payload,sizeof(replacement_payload))){
        BOOL restored=put(file,original_payload,sizeof(original_payload))&&contents(file,original_payload,sizeof(original_payload));
        CloseHandle(file);logline(restored?"FAIL_WRITE_ROLLED_BACK\r\n":"FAIL_WRITE_ROLLBACK_FAILED\r\n");shutdown_pe();
    }
    SetFileTime(file,&a.ftCreationTime,&a.ftLastAccessTime,&a.ftLastWriteTime);FlushFileBuffers(file);CloseHandle(file);
    if(!inspect(path0,&a,&already0)||!inspect(path1,&after,&already1)||!already0||!already1||!same_file(&a,&after)){
        logline("FAIL_POST_WRITE_HARD_LINK_VERIFICATION\r\n");shutdown_pe();
    }
    logline("SUCCESS_SIGNED_PAYLOAD_BOTH_PATHS_AND_HARD_LINKS_VERIFIED\r\n");
    shutdown_pe();
}
