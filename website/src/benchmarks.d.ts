declare module '@generated/benchmarks/default/*.json' {
  import type {LoadedRun} from '@site/src/lib/benchmarks';

  const runs: LoadedRun[];
  export default runs;
}
