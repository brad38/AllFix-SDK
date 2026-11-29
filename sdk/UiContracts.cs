using System.Text.Json;
using System.Text.Json.Serialization;

namespace AllFix.Addons;

/// <summary>Optional ui.json document in a declarative addon package.</summary>
public sealed record UiDocument(int SchemaVersion, UiContribution[] Contributions)
{
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public IReadOnlyDictionary<string, JsonElement>? State { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public IReadOnlyDictionary<string, JsonElement[]>? Collections { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public UiAsset[]? Assets { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public UiTheme? Theme { get; init; }
}

public sealed record UiContribution(string Id, string Point, UiNode[] Components)
{
    public int Order { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Title { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public UiPageNavigation? Navigation { get; init; }
}

public sealed record UiPageNavigation
{
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? Presentation { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public bool? Directional { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public IReadOnlyDictionary<string, string>? Shortcuts { get; init; }
}

public sealed record UiNode(string Id, string Kind)
{
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public IReadOnlyDictionary<string, JsonElement>? Props { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public UiNode[]? Children { get; init; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public UiCondition? When { get; init; }
}

public sealed record UiCondition(string Path, string Op,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] JsonElement? Value = null);
public sealed record UiBinding(string Bind,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Format = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] JsonElement? Fallback = null);
public sealed record UiAsset(string Id, string Path, string Sha256);
public sealed record UiTheme(IReadOnlyDictionary<string, JsonElement> Tokens, int Order = 0);
