# Gradle

Use the repository's reviewed [Gradle wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) and the narrowest relevant module task. Verify distribution provenance before accepting wrapper changes. For [Maven](https://maven.apache.org/wrapper/), follow the same policy with the existing reactor and profiles.

Use the toolchain selected by the build. Inspect changes to [dependency locks](https://docs.gradle.org/current/userguide/dependency_locking.html) independently of generated build output. Run the affected module's verification tasks and consumer checks for a public API change. Never regenerate wrappers or locks during ordinary environment restoration.

For an existing service module, adapt these examples to its actual task names. Run from the wrapper root.

```sh
./gradlew :service:test --tests OrderServiceTest
./gradlew :service:check
```

Use [test filters](https://docs.gradle.org/current/userguide/java_testing.html) while iterating. Confirm the intended tests ran. Check whether integration and Cucumber suites have separate tasks. Run the configured Spotless or Checkstyle verification, such as `./gradlew :service:spotlessCheck` where installed. Investigate formatting failures before applying a repository-wide rewrite. Preserve version catalogs and convention plugins.
