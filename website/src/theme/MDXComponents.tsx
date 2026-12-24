import MDXComponents from '@theme-original/MDXComponents';
import ResponsiveTable from '@site/src/components/ResponsiveTable';
import {BenchmarkChart} from '@site/src/components/BenchmarkChart';
import {BloodStamp, OutArrow} from '@site/src/components/BloodPrimitives';

export default {
  ...MDXComponents,
  table: ResponsiveTable,
  BenchmarkChart,
  BloodStamp,
  OutArrow,
};
