#include "WidgetBlueprintBuilderLibrary.h"

#include "Blueprint/WidgetTree.h"
#include "Components/PanelWidget.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "WidgetBlueprint.h"

bool UWidgetBlueprintBuilderLibrary::IsWidgetTreeEmpty(UWidgetBlueprint* WidgetBlueprint)
{
	return IsValid(WidgetBlueprint) && WidgetBlueprint->WidgetTree && !WidgetBlueprint->WidgetTree->RootWidget;
}

UWidget* UWidgetBlueprintBuilderLibrary::AddWidget(UWidgetBlueprint* WidgetBlueprint, TSubclassOf<UWidget> WidgetClass,
	FName WidgetName, UPanelWidget* Parent, bool bIsVariable)
{
	if (!IsValid(WidgetBlueprint) || !WidgetBlueprint->WidgetTree || !WidgetClass)
	{
		return nullptr;
	}

	UWidgetTree* WidgetTree = WidgetBlueprint->WidgetTree;
	WidgetTree->Modify();

	UWidget* Widget = WidgetTree->ConstructWidget<UWidget>(WidgetClass, WidgetName);
	Widget->bIsVariable = bIsVariable;

	// Gives the widget the GUID the Blueprint compiler expects for every named widget.
	WidgetBlueprint->OnVariableAdded(Widget->GetFName());

	if (Parent)
	{
		Parent->AddChild(Widget);
	}
	else
	{
		WidgetTree->RootWidget = Widget;
	}

	FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(WidgetBlueprint);
	return Widget;
}

UWidget* UWidgetBlueprintBuilderLibrary::FindWidget(UWidgetBlueprint* WidgetBlueprint, FName WidgetName)
{
	if (!IsValid(WidgetBlueprint) || !WidgetBlueprint->WidgetTree)
	{
		return nullptr;
	}
	return WidgetBlueprint->WidgetTree->FindWidget(WidgetName);
}
