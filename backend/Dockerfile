# Build stage
FROM maven:3.10.0-eclipse-temurin-27@sha256:a83dca2f65c72ace081f55a63231adbd6d88741caa4fdc68f7d5c9e450d1070c AS build
ENV MAVEN_OPTS="-Daether.transport.http.retryHandler.count=8 -Daether.transport.http.retryHandler.interval=10000 -Daether.transport.http.retryHandler.intervalMax=120000"
WORKDIR /app/backend
COPY backend/pom.xml .
COPY backend/src ./src
COPY contracts /app/contracts
RUN --mount=type=cache,target=/root/.m2 mvn -B -ntp clean package -DskipTests

# Run stage
FROM eclipse-temurin:17-jre-alpine@sha256:2b4113ae80e31f103b284dd3bc3e008add670cf8555417b5b289fa1128f2f0a3
WORKDIR /app
ARG OS_PATCH_EPOCH=2026-12-08
RUN test -n "$OS_PATCH_EPOCH" && apk upgrade --no-cache
COPY --from=build /app/backend/target/*.jar app.jar
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
