import MDXComponents from '@theme-original/MDXComponents';
import ResponsiveTable from '@site/src/components/ResponsiveTable';
import {
  BenchmarkRace,
  BenchmarkResults,
} from '@site/src/components/BenchmarkResults';
import {BloodStamp, OutArrow} from '@site/src/components/BloodPrimitives';
import * as DocFigures from '@site/src/components/DocFigures';
import {DocTitle} from '@site/src/components/DocTitle';
import {MechanismFigure} from '@site/src/components/Mechanisms';

export default {
  ...MDXComponents,
  ...DocFigures,
  MechanismFigure,
  h1: DocTitle,
  table: ResponsiveTable,
  BenchmarkRace,
  BenchmarkResults,
  BloodStamp,
  OutArrow,
};
