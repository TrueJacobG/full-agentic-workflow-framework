# Maven

Select the project's wrapper and JDK. Scope a [multi-module build](https://maven.apache.org/guides/mini/guide-multiple-modules.html) to changed modules and required dependencies. Include affected dependents when contracts change. Verify test profiles target only approved local resources.

Use `./mvnw -pl service -am verify` for a service module and its prerequisites after checking plugin bindings and active profiles. In a single module, use `./mvnw -Dtest=OrderServiceTest test` when Surefire owns unit tests. Verify the intended class ran. Check integration reports separately. Where configured, run `./mvnw spotless:check` or the project's Checkstyle gate. Preserve inherited plugin versions and dependency management.
