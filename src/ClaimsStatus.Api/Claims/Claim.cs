namespace ClaimsStatus.Api.Claims;

/// <summary>Where a claim is in its lifecycle.</summary>
public enum ClaimStage
{
    Received,
    InReview,
    AwaitingDocuments,
    Approved,
    PaymentScheduled,
    Closed,
}

/// <summary>The claims handler and the team that owns the claim.</summary>
public sealed record Handler(string Name, string Team);

/// <summary>Policy holder contact details. Classified PII: never log it or return it from the API.</summary>
public sealed record PolicyHolder(string Name, string Email);

/// <summary>A motor or home insurance claim as held by the claims-core system.</summary>
public sealed record Claim(
    string Id,
    ClaimStage Stage,
    DateOnly SubmittedOn,
    DateOnly LastUpdated,
    Handler Handler,
    PolicyHolder PolicyHolder);
