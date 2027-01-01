# osnovajs

A static, strict-only JavaScript compiler targeting Osnova Core packages
(`.osnc`). The compiler is being written in Osnova. This repository is at
the design stage.

The frontend reads source files, infers types and bounds, and writes one
deterministic package. It must work without running JavaScript, invoking
subprocesses or linking the Osnova compiler. Osnova checks the package
independently before building the executable.

The first milestone is a program that compiles `console.log(1 + 2)` and
prints `3`. Later milestones cover ES modules, scalar functions, records,
arrays and statically bounded initialization.

## Planned workflow

```sh
osnova build -o osnovajs src
osnova trust --json src
./osnovajs example.js example.osnc
osnova build -o example example.osnc
./example
```

Both compiler and output must stay within declared capacities, without
`Grow` or `Busy`. An unproved operation must identify the JavaScript
location, missing fact and applicable axiom. Constant evaluation requires
known inputs, purity, proven termination and a deterministic work budget.

## License

[MIT](LICENSE)
