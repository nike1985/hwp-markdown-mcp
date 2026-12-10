# Compare the submitted fields. The registry can enrich the envelope and the
# repository metadata, while the installation instructions must match exactly.
.server as $actual
| $expected[0] as $submitted
| all($submitted | paths(scalars);
      . as $path | ($actual | getpath($path)) == ($submitted | getpath($path)))
  and ($actual.packages == $submitted.packages)
  and (($actual.remotes // []) == ($submitted.remotes // []))
