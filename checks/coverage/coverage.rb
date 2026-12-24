# Measures test coverage with Ruby's own Coverage, so the project needs no gem.
# FF_COVERAGE_DIR=/private/folder RUBYOPT=-r/FF/checks/coverage/coverage.rb bundle exec rspec FILES
require "coverage"

folder = ENV["FF_COVERAGE_DIR"]
root = "#{Dir.pwd}/"

if folder && File.directory?(folder)
  Coverage.start
  at_exit do
    next unless Coverage.running?

    report = Coverage.peek_result.map do |file, lines|
      next if !file.start_with?(root) || file.start_with?("#{root}vendor/")

      hits = lines.each_with_index.map { |count, i| "DA:#{i + 1},#{count}" if count }
      ["SF:#{file[root.size..-1]}", *hits.compact, "end_of_record"].join("\n")
    end.compact
    unless report.empty?
      File.write(File.join(folder, "#{Process.pid}.info"), "#{report.join("\n")}\n")
    end
  end
end
