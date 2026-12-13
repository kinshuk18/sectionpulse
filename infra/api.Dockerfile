FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY api/.mvn .mvn
COPY api/mvnw api/pom.xml ./
RUN ./mvnw -q -B dependency:go-offline
COPY api/src src
RUN ./mvnw -q -B -DskipTests package

FROM eclipse-temurin:21-jre
RUN useradd --uid 10001 app
USER app
COPY --from=build /src/target/api-0.1.0.jar /app.jar
COPY reports/officer_views.json reports/section_cards.json /reports/
ENV INSIGHTS_DIR=/reports
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70", "-jar", "/app.jar"]
