import MDXComponents from '@theme-original/MDXComponents';
import ResponsiveTable from '@site/src/components/ResponsiveTable';
import {
  BenchmarkRace,
  BenchmarkResults,
} from '@site/src/components/BenchmarkResults';
import {BloodStamp, OutArrow} from '@site/src/components/BloodPrimitives';

export default {
  ...MDXComponents,
  table: ResponsiveTable,
  BenchmarkRace,
  BenchmarkResults,
  BloodStamp,
  OutArrow,
};
