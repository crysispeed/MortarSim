#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "WidgetBlueprintBuilderLibrary.generated.h"

class UPanelWidget;
class UWidget;
class UWidgetBlueprint;

/**
 * Lets the Python setup script build a Widget Blueprint's layout.
 * Python can create widgets and set their properties, but the widget tree itself (root widget,
 * variable GUIDs) is not exposed to it. These two functions fill exactly that gap.
 */
UCLASS()
class UWidgetBlueprintBuilderLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** True if the Widget Blueprint has no widgets yet (so a script may build it without overwriting anyone's work). */
	UFUNCTION(BlueprintCallable, Category = "MortarSim|Editor")
	static bool IsWidgetTreeEmpty(UWidgetBlueprint* WidgetBlueprint);

	/**
	 * Creates a widget inside the Widget Blueprint.
	 * Parent = nullptr makes it the root widget; otherwise it is added as a child of Parent.
	 * bIsVariable = true for widgets the C++ binds by name (BindWidget).
	 */
	UFUNCTION(BlueprintCallable, Category = "MortarSim|Editor")
	static UWidget* AddWidget(UWidgetBlueprint* WidgetBlueprint, TSubclassOf<UWidget> WidgetClass, FName WidgetName,
		UPanelWidget* Parent, bool bIsVariable);

	/** Finds a widget in the Widget Blueprint's tree by name, or nullptr. Lets a script edit a layout that already exists. */
	UFUNCTION(BlueprintCallable, Category = "MortarSim|Editor")
	static UWidget* FindWidget(UWidgetBlueprint* WidgetBlueprint, FName WidgetName);
};
