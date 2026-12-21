#pragma once
#include "CoreMinimal.h"

// Native integration reference: compile and test on the target Unreal version.
class EVERCOREHOST_API FEvercoreHostClient
{
public:
    static bool QueryStatus(int32 Port, const FString& Token, TFunction<void(bool,int32,FString)> Completion);
    static bool Advance(int32 Port, const FString& Token, int64 Revision, int32 Days, TFunction<void(bool,int32,FString)> Completion);
    static bool Send(int32 Port, const FString& Token, bool bCommand,
                     const FString& Json, TFunction<void(bool,int32,FString)> Completion);
};
