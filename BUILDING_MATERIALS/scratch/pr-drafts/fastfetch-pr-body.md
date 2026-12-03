## Summary

Adds the Sunshine OS logo (Arch-based desktop distribution, `ID=sunshineos`). The art is the project's own logo (flame-shaped A with a sun) converted to `#`, 14 rows x 33 columns, two colors (`$1` orange, `$2` gold).

## Related issue (required for new logos for new distros)

Closes #<number of the Logo Request issue>

## Changes

- `src/logo/ascii/s/sunshineos.txt`: the logo
- `src/logo/ascii/s.inc`: registers it as `SunshineOS` (matches `ID=sunshineos`)

## Screenshots

(output of `fastfetch --logo-type builtin --logo sunshineos`)

## Checklist

- [x] I have tested my changes locally.
