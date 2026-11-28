using System.Text.RegularExpressions;

namespace ClaimsStatus.Api.Claims;

public static partial class ClaimStatusEndpoints
{
    public static IEndpointRouteBuilder MapClaimStatusEndpoints(this IEndpointRouteBuilder routes)
    {
        var claims = routes.MapGroup("/api/claims").WithTags("Claims");
        claims.MapGet("/{claimId}/status", GetStatus).WithName("GetClaimStatus");
        return routes;
    }

    internal static IResult GetStatus(string claimId, IClaimStore store)
    {
        if (!ClaimIdPattern().IsMatch(claimId))
        {
            return Results.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "Invalid claim reference",
                detail: "Claim references look like C-1001.");
        }

        var claim = store.Find(claimId);
        if (claim is null)
        {
            return Results.Problem(
                statusCode: StatusCodes.Status404NotFound,
                title: "Claim not found",
                detail: $"We couldn't find claim {claimId.ToUpperInvariant()}. Check the reference on your claim letter.");
        }

        return Results.Ok(ClaimStatusResponse.From(claim));
    }

    [GeneratedRegex("^(C|LC)-[0-9]{4,6}$", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex ClaimIdPattern();
}

/// <summary>What a customer sees about their claim. Contains no policy-holder data.</summary>
public sealed record ClaimStatusResponse(
    string ClaimId,
    string Status,
    string StatusDescription,
    DateOnly LastUpdated,
    string AssignedTeam)
{
    public static ClaimStatusResponse From(Claim claim) => new(
        claim.Id,
        claim.Stage.ToString(),
        Describe(claim.Stage),
        claim.LastUpdated,
        claim.Handler.Team);

    private static string Describe(ClaimStage stage) => stage switch
    {
        ClaimStage.Received => "We have received your claim.",
        ClaimStage.InReview => "A claims handler is reviewing your claim.",
        ClaimStage.AwaitingDocuments => "We are waiting for documents from you.",
        ClaimStage.Approved => "Your claim has been approved.",
        ClaimStage.PaymentScheduled => "Your payment has been scheduled.",
        ClaimStage.Closed => "Your claim is closed.",
        _ => "Your claim is being processed.",
    };
}
