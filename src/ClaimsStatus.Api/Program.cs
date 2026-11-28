using Azure.Monitor.OpenTelemetry.AspNetCore;
using ClaimsStatus.Api.Claims;
using OpenTelemetry.Resources;

var builder = WebApplication.CreateBuilder(args);

// The deployment pipeline sets APP_VERSION to the git SHA, so every request and exception in
// Application Insights carries the release that served it (used by ops/monitor to spot bad releases).
var appVersion = builder.Configuration["APP_VERSION"] ?? "dev";

builder.Services.AddProblemDetails();
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton<IClaimStore>(_ => InMemoryClaimStore.FromSeed());

var telemetry = builder.Services.AddOpenTelemetry()
    .ConfigureResource(resource => resource.AddService(serviceName: "claims-status", serviceVersion: appVersion));
if (!string.IsNullOrWhiteSpace(builder.Configuration["APPLICATIONINSIGHTS_CONNECTION_STRING"]))
{
    telemetry.UseAzureMonitor();
}

var app = builder.Build();

app.UseExceptionHandler();
app.UseStatusCodePages();
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/healthz", () => Results.Ok(new { status = "ok" }));
app.MapGet("/version", () => Results.Ok(new { version = appVersion }));
app.MapClaimStatusEndpoints();

app.Run();

public partial class Program;
