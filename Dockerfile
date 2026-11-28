# syntax=docker/dockerfile:1
FROM mcr.microsoft.com/dotnet/sdk:11.0 AS build
WORKDIR /src
COPY src/ClaimsStatus.Api/ClaimsStatus.Api.csproj src/ClaimsStatus.Api/
RUN dotnet restore src/ClaimsStatus.Api/ClaimsStatus.Api.csproj
COPY src/ src/
RUN dotnet publish src/ClaimsStatus.Api/ClaimsStatus.Api.csproj -c Release -o /app --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble-chiseled AS runtime
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION} \
    ASPNETCORE_HTTP_PORTS=8080
WORKDIR /app
COPY --from=build /app .
EXPOSE 8080
ENTRYPOINT ["dotnet", "ClaimsStatus.Api.dll"]
