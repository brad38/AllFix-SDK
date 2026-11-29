using System.Text.Json;
using System.Text.Json.Serialization;

namespace AllFix.Addons;

public sealed record ExtensionDocument(int SchemaVersion, ExtensionPage[] Pages, ExtensionAction[] Actions)
{
    public ExtensionDependency[] Dependencies { get; init; } = [];
    public ExtensionSubscription[] Subscriptions { get; init; } = [];
    public ExtensionSetting[] Settings { get; init; } = [];
    public ExtensionCapability[] Provides { get; init; } = [];
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string[]? EventTopics { get; init; }
}

public sealed record ExtensionPage(string Id, string Title, ExtensionCard[] Cards, string Placement = "sidebar");
public sealed record ExtensionCard(string Id, string Title,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Text, string[] Actions);
public sealed record ExtensionAction(string Id, string Title, ExtensionStep[] Steps)
{
    public ExtensionField[] Fields { get; init; } = [];
}

public sealed record ExtensionField(string Id, string Label, string Type = "text",
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string[]? Choices = null);
public sealed record ExtensionSetting(string Id, string Label, string Type, JsonElement Default,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string[]? Choices = null);
public sealed record ExtensionCapability(string Id, string Version);
public sealed record ExtensionDependency(string Capability, string Version,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Provider = null, bool Optional = false);
public sealed record ExtensionSubscription(string Event, string Action)
{
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? EnabledSetting { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public JsonElement? Filter { get; init; }
}

public sealed record ExtensionStep(string Kind)
{
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Text { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Title { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Key { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public JsonElement? Value { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Capability { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Provider { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Version { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Path { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Source { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Sha256 { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Service { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Operation { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public JsonElement? Arguments { get; init; }
}
