using System.Text.Json;

namespace AllFix.Addons;

public static class Protocol
{
    public const string Version = "1.0";
    public const string SdkVersion = "1.9.0";
    public static readonly JsonSerializerOptions Json = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        MaxDepth = 24
    };
}

public sealed record AddonManifest(int ManifestVersion, string Id, string Name, string Version, string ApiVersion,
    string Entrypoint, string[] Capabilities, string[] Permissions, int Priority = 0,
    string? Author = null, string? Description = null, string? MinSdkVersion = null, string? MaxSdkVersion = null)
{
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public AddonUpdateSource? Update { get; init; }
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public string? Extension { get; init; }
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public string? Ui { get; init; }
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public string? Program { get; init; }
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public string[]? ServiceOrigins { get; init; }
}
public sealed record AddonUpdateSource(string Repository, string AssetName, bool IncludePrereleases = false);
public sealed record CapabilityRequest(string ApiVersion, Guid Id, string Capability, JsonElement Payload);
public sealed record CapabilityResponse(string ApiVersion, Guid Id, string Status, JsonElement? Result,
    string? Code = null, string? Message = null);
public sealed record CapabilityProgress(Guid Id, int? Percent, string Message);
public sealed record CapabilityRule(string Capability, JsonElement Match, JsonElement Result);
public sealed record CapabilityDocument(CapabilityRule[] Responses);
public sealed record RecipeFile(string Path, long Size = 0, string? Sha256 = null, long? MinSize = null,
    string? MagicHex = null, long? MaxSize = null, string? Sha1 = null, string? Scope = null, string? ProfileFolder = null,
    string? Crc32 = null);
public sealed record RecipeInput(string Id, string? Sha256, string? Name = null, string? Description = null,
    string? Kind = null, string[]? Extensions = null, bool Required = true, long? Size = null,
    string? MagicHex = null, string? VerifyFile = null, string? Sha1 = null, RecipeFile[]? Files = null,
    string? Md5 = null, long? MinSize = null, long? MaxSize = null,
    bool ValidateCueReferences = false);
public sealed record RecipeOperation(string Kind, string Target, string? Source = null,
    string? Scope = null, string[]? ProfileFolders = null);
public sealed record RecipeAsset(string Name, string Target, long Size, string Sha256, string Kind = "payload");
public sealed record RecipeJavaLauncher(string Jar, string Runtime = "java-21", string? WorkingDirectory = null,
    string? MainClass = null, string[]? Classpath = null, string[]? JvmOptions = null,
    string? ProgramArgumentsProfile = null);
public sealed record RecipePreparationMedia(string Id, string Kind, string[] Extensions, string Version);
// Local host state only. A fingerprint is not a proof of edition, authorization,
// successful compilation, or permission to execute any external process.
public sealed record LocalPreparationMediaReference(string MediaId, string Kind, string LocalPath,
    long Size, string Sha256, int FileCount);
public sealed record InstallationRecipeDocument(int SchemaVersion, string ProjectId, string Tag, string SourceUrl,
    RecipeOperation[] Operations, string[] RequiredFiles, RecipeInput[] Inputs, string? ManualSteps = null, string? LaunchFile = null,
    RecipeFile[]? FirstRunFiles = null, string[]? Prerequisites = null, RecipeAsset[]? Assets = null,
    RecipeJavaLauncher? JavaLauncher = null, string? InstallerProfile = null, string? BuildProfile = null, [property: System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] RecipePreparationMedia[]? PreparationMedia = null);
public sealed record InstallationInputResult(string File);

public sealed record RemoteRecipeSource(string? Repository, string? Ref, string IndexPath, string? BaseUrl = null)
{
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public string? CatalogRef { get; init; }
}
public sealed record RemoteRecipeIndex(int IndexFormatVersion, RemoteRecipeEntry[] Recipes)
{
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public string? Channel { get; init; }
}
public sealed record RemoteRecipeEntry(string GameId, string ProjectId, string Repository, string Tag,
    int SchemaVersion, string Path, string Sha256, string Status, bool HasInputs = false, bool HasManualSteps = false)
{
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public string? MinSdkVersion { get; init; }
}
