#pragma once
#include "CoreMinimal.h"

// Native integration reference: compile and test on the target Unreal version.
class EVERCOREHOST_API FEvercoreHostClient
{
public:
    static bool Send(int32 Port, const FString& Token, bool bCommand,
                     const FString& Json, TFunction<void(bool,int32,FString)> Completion);
};
