#include "EvercoreHostClient.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Modules/ModuleManager.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, EvercoreHost)

bool FEvercoreHostClient::Send(int32 Port, const FString& Token, bool bCommand,
                              const FString& Json, TFunction<void(bool,int32,FString)> Completion)
{
    if (Port < 1 || Port > 65535 || Token.Len() < 32 || Token.Len() > 256 ||
        FTCHARToUTF8(*Json).Length() > 8192 || !Completion) return false;
    for (TCHAR C : Token) if (!FChar::IsAlnum(C) || C > 127) return false;
    auto Request = FHttpModule::Get().CreateRequest();
    Request->SetURL(FString::Printf(TEXT("http://127.0.0.1:%d/v1/%s"), Port, bCommand ? TEXT("command") : TEXT("query")));
    Request->SetVerb(TEXT("POST"));
    Request->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
    Request->SetHeader(TEXT("Authorization"), TEXT("Bearer ") + Token);
    Request->SetContentAsString(Json);
    Request->SetTimeout(10.0f);
    Request->OnProcessRequestComplete().BindLambda([Completion=MoveTemp(Completion)](FHttpRequestPtr, FHttpResponsePtr Response, bool bConnected)
    {
        const int32 Code = Response.IsValid() ? Response->GetResponseCode() : 0;
        const bool bOK = bConnected && Code == 200 && Response.IsValid() && Response->GetContent().Num() <= 16*1024*1024;
        Completion(bOK, Code, bOK ? Response->GetContentAsString() : FString());
    });
    return Request->ProcessRequest();
}
