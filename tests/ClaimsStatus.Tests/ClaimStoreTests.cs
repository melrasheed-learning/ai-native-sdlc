using ClaimsStatus.Api.Claims;

namespace ClaimsStatus.Tests;

public sealed class ClaimStoreTests
{
    private readonly InMemoryClaimStore _store = InMemoryClaimStore.FromSeed();

    [Fact]
    public void Seed_data_loads_current_and_migrated_claims()
    {
        Assert.Contains(_store.All, c => c.Id.StartsWith("C-", StringComparison.Ordinal));
        Assert.Contains(_store.All, c => c.Id.StartsWith("LC-", StringComparison.Ordinal));
    }

    [Fact]
    public void Find_ignores_case()
    {
        Assert.NotNull(_store.Find("c-1001"));
    }

    [Fact]
    public void Find_returns_null_for_an_unknown_claim()
    {
        Assert.Null(_store.Find("C-0000"));
    }

    [Fact]
    public void Status_response_describes_the_stage_in_plain_language()
    {
        var claim = _store.Find("C-1003")!;

        var response = ClaimStatusResponse.From(claim);

        Assert.Equal("AwaitingDocuments", response.Status);
        Assert.Equal("We are waiting for documents from you.", response.StatusDescription);
        Assert.Equal("Home claims", response.AssignedTeam);
    }
}
