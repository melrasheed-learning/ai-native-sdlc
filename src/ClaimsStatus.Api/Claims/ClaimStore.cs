using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClaimsStatus.Api.Claims;

/// <summary>Read access to claims. Production would call the claims-core API; the demo uses seeded data.</summary>
public interface IClaimStore
{
    Claim? Find(string claimId);

    IReadOnlyCollection<Claim> All { get; }
}

/// <summary>
/// In-memory claims loaded from <c>claims.seed.json</c>: current claims (C-) plus claims imported from the
/// 2019 legacy platform (LC-).
/// </summary>
public sealed class InMemoryClaimStore : IClaimStore
{
    private const string SeedResource = "ClaimsStatus.Api.Claims.claims.seed.json";

    private static readonly JsonSerializerOptions SeedOptions = new(JsonSerializerDefaults.Web)
    {
        Converters = { new JsonStringEnumConverter() },
    };

    private readonly Dictionary<string, Claim> _claims;

    public InMemoryClaimStore(IEnumerable<Claim> claims)
    {
        _claims = claims.ToDictionary(c => c.Id, StringComparer.OrdinalIgnoreCase);
    }

    public IReadOnlyCollection<Claim> All => _claims.Values;

    public static InMemoryClaimStore FromSeed() => new(LoadSeed());

    public Claim? Find(string claimId) => _claims.GetValueOrDefault(claimId);

    private static List<Claim> LoadSeed()
    {
        using var stream = typeof(InMemoryClaimStore).Assembly.GetManifestResourceStream(SeedResource)
            ?? throw new InvalidOperationException($"Embedded resource {SeedResource} is missing.");
        return JsonSerializer.Deserialize<List<Claim>>(stream, SeedOptions)
            ?? throw new InvalidOperationException("Claim seed data is empty.");
    }
}
