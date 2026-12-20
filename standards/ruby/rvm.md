# RVM

Honor the project's [RVM](https://rvm.io/workflow/projects) version and gemset after reviewing repository startup instructions. Use [Bundler](https://guides.rubygems.org/using_bundler_in_applications/) with the existing lockfile. Avoid global gem changes and unrelated dependency resolution.

Compare `ruby -v` and `bundle check` with the project's pinned runtime and lockfile before diagnosing a test failure. Resolve a mismatched shell locally. Avoid changing the machine default or trusting an unfamiliar project startup file.
