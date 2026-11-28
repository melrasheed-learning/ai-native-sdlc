using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;

namespace ClaimsStatus.Tests;

public sealed class ClaimStatusApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    private readonly HttpClient _client = factory.CreateClient();

    [Fact]
    public async Task Returns_status_for_a_known_claim()
    {
        var response = await _client.GetAsync("/api/claims/C-1002/status");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var body = await response.Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("C-1002", body.GetProperty("claimId").GetString());
        Assert.Equal("InReview", body.GetProperty("status").GetString());
        Assert.Equal("Motor claims", body.GetProperty("assignedTeam").GetString());
        Assert.Equal("2026-11-21", body.GetProperty("lastUpdated").GetString());
    }

    [Fact]
    public async Task Claim_references_are_case_insensitive()
    {
        var response = await _client.GetAsync("/api/claims/c-1004/status");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }

    [Fact]
    public async Task Returns_404_problem_for_an_unknown_claim()
    {
        var response = await _client.GetAsync("/api/claims/C-9999/status");

        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
        Assert.Equal("application/problem+json", response.Content.Headers.ContentType?.MediaType);
    }

    [Theory]
    [InlineData("1001")]
    [InlineData("C-1")]
    [InlineData("X-1001")]
    [InlineData("C-1001;DROP")]
    public async Task Returns_400_problem_for_a_malformed_reference(string claimId)
    {
        var response = await _client.GetAsync($"/api/claims/{Uri.EscapeDataString(claimId)}/status");

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        Assert.Equal("application/problem+json", response.Content.Headers.ContentType?.MediaType);
    }

    [Fact]
    public async Task Never_returns_policy_holder_data()
    {
        var json = await _client.GetStringAsync("/api/claims/C-1001/status");

        Assert.DoesNotContain("Jordan", json, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("@example.com", json, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("policyHolder", json, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Health_endpoint_reports_ok()
    {
        var response = await _client.GetAsync("/healthz");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }

    [Fact]
    public async Task Version_endpoint_reports_the_release()
    {
        var body = await _client.GetFromJsonAsync<JsonElement>("/version");

        Assert.False(string.IsNullOrWhiteSpace(body.GetProperty("version").GetString()));
    }

    [Fact]
    public async Task Serves_the_claim_tracking_page()
    {
        var html = await _client.GetStringAsync("/");

        Assert.Contains("Track your claim", html);
    }
}
