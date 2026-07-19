#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winhttp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>

static FILE* g_log = NULL;
static void dlog(const char* fmt, ...) {
    if (!g_log) { g_log = fopen("C:\vn_hook.log", "a"); if (!g_log) return; }
    va_list ap; va_start(ap, fmt);
    vfprintf(g_log, fmt, ap); va_end(ap);
    fflush(g_log);
}

typedef BOOL (WINAPI *TW_t)(HDC,int,int,LPCWSTR,int);
typedef BOOL (WINAPI *ETW_t)(HDC,int,int,UINT,const RECT*,LPCWSTR,UINT,const INT*);
static TW_t Real_TW = NULL;
static ETW_t Real_ETW = NULL;

#define MAX_CACHE 2048
typedef struct { WCHAR *orig; WCHAR *trans; } CE;
static CE g_cache[MAX_CACHE];
static int g_cc = 0;
static CRITICAL_SECTION g_cs;
static volatile LONG g_init = 0;

static WCHAR* do_trans(const WCHAR* text) {
    if (!text || !*text) return NULL;
    int tl = (int)wcslen(text);
    if (tl < 1 || tl > 2000) return NULL;
    int hk = 0;
    for (int i = 0; i < tl && i < 100; i++) {
        if (text[i] >= 0x3040 && text[i] <= 0x30FF) { hk = 1; break; }
    }
    if (!hk) return NULL;
    EnterCriticalSection(&g_cs);
    for (int i = 0; i < g_cc; i++) {
        if (wcscmp(g_cache[i].orig, text) == 0) {
            WCHAR* r = g_cache[i].trans;
            LeaveCriticalSection(&g_cs); return r;
        }
    }
    LeaveCriticalSection(&g_cs);

    WCHAR url[8192], enc[4096];
    int el = 0;
    for (int i = 0; i < tl && el < 4000; i++) {
        WCHAR c = text[i];
        if ((c>=L'a'&&c<=L'z')||(c>=L'A'&&c<=L'Z')||(c>=L'0'&&c<=L'9')||c==L'-'||c==L'_'||c==L'.'||c==L'~') enc[el++]=c;
        else if (c==L' ') enc[el++]=L'+';
        else { wsprintfW(&enc[el], L"%%%02X%%%02X", (c>>8)&0xFF, c&0xFF); el+=6; }
    }
    enc[el]=0;
    wsprintfW(url, L"/translate?from=ja&to=zh-TW&text=%s", enc);

    HINTERNET hs=WinHttpOpen(L"VNT/1.0",0,NULL,NULL,0);
    if(!hs) return NULL;
    HINTERNET hc=WinHttpConnect(hs,L"127.0.0.1",18888,0);
    if(!hc){WinHttpCloseHandle(hs);return NULL;}
    HINTERNET hr=WinHttpOpenRequest(hc,L"GET",url,NULL,NULL,NULL,0);
    if(!hr){WinHttpCloseHandle(hc);WinHttpCloseHandle(hs);return NULL;}
    WinHttpSetTimeouts(hr,2000,5000,5000,5000);
    if(!WinHttpSendRequest(hr,NULL,0,NULL,0,0,0)||!WinHttpReceiveResponse(hr,NULL)){
        WinHttpCloseHandle(hr);WinHttpCloseHandle(hc);WinHttpCloseHandle(hs);return NULL;
    }
    static WCHAR resp[4096];
    DWORD tot=0,n=0;
    while(WinHttpReadData(hr,resp+tot,sizeof(resp)-tot-2,&n)&&n>0) tot+=n;
    resp[tot]=0;
    WinHttpCloseHandle(hr);WinHttpCloseHandle(hc);WinHttpCloseHandle(hs);
    if(tot==0||wcscmp(resp,text)==0) return NULL;

    EnterCriticalSection(&g_cs);
    if(g_cc<MAX_CACHE){
        size_t os=(wcslen(text)+1)*sizeof(WCHAR),ts=(wcslen(resp)+1)*sizeof(WCHAR);
        g_cache[g_cc].orig=malloc(os); g_cache[g_cc].trans=malloc(ts);
        if(g_cache[g_cc].orig&&g_cache[g_cc].trans){wcscpy(g_cache[g_cc].orig,text);wcscpy(g_cache[g_cc].trans,resp);g_cc++;}
    }
    LeaveCriticalSection(&g_cs);
    return resp;
}

BOOL WINAPI Hook_TW(HDC hdc,int x,int y,LPCWSTR text,int count){
    if(text&&*text){dlog("[TW] %ls
",text);WCHAR* tr=do_trans(text);if(tr)text=tr;}
    return Real_TW(hdc,x,y,text,count);
}
BOOL WINAPI Hook_ETW(HDC hdc,int x,int y,UINT opts,const RECT* r,LPCWSTR text,UINT count,const INT* dx){
    if(text&&*text){dlog("[ETW] %ls
",text);WCHAR* tr=do_trans(text);if(tr)text=tr;}
    return Real_ETW(hdc,x,y,opts,r,text,count,dx);
}

static UINT64 g_t1=0,g_t2=0; static BYTE g_o1[14]={0},g_o2[14]={0};
static BOOL do_hook(void* tgt,void* hk,UINT64* tr,BYTE* orig){
    DWORD old;
    if(!VirtualProtect(tgt,14,PAGE_EXECUTE_READWRITE,&old)) return 0;
    memcpy(orig,tgt,14);
    *tr=(UINT64)VirtualAlloc(NULL,32,MEM_COMMIT|MEM_RESERVE,PAGE_EXECUTE_READWRITE);
    if(!*tr) return 0;
    memcpy((void*)*tr,orig,14);
    BYTE* tp=(BYTE*)*tr; tp[14]=0xFF;tp[15]=0x25;*(DWORD*)(tp+16)=0;*(UINT64*)(tp+20)=(UINT64)tgt+14;
    BYTE* p=(BYTE*)tgt; p[0]=0xFF;p[1]=0x25;*(DWORD*)(p+2)=0;*(UINT64*)(p+6)=(UINT64)hk;
    VirtualProtect(tgt,14,old,&old); return 1;
}

static void install_hooks(void){
    dlog("[hook] start
");
    HMODULE h=GetModuleHandleW(L"gdi32.dll");
    if(!h){dlog("[hook] no gdi32
");return;}
    dlog("[hook] gdi32=%p
",(void*)h);
    void* p1=(void*)GetProcAddress(h,"TextOutW");
    void* p2=(void*)GetProcAddress(h,"ExtTextOutW");
    dlog("[hook] TW=%p ETW=%p
",p1,p2);
    if(p1&&do_hook(p1,Hook_TW,&g_t1,g_o1)){Real_TW=(TW_t)g_t1;dlog("[hook] TW ok
");}
    else dlog("[hook] TW fail
");
    if(p2&&do_hook(p2,Hook_ETW,&g_t2,g_o2)){Real_ETW=(ETW_t)g_t2;dlog("[hook] ETW ok
");}
    else dlog("[hook] ETW fail
");
}

BOOL WINAPI DllMain(HINSTANCE h,DWORD r,LPVOID v){
    if(r==DLL_PROCESS_ATTACH){
        if(InterlockedCompareExchange(&g_init,1,0)==0){
            dlog("[dll] loaded
");
            InitializeCriticalSection(&g_cs);
            DisableThreadLibraryCalls(h);
            install_hooks();
        }
    }
    return 1;
}
