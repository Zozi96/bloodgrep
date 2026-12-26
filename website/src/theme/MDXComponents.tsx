import MDXComponents from '@theme-original/MDXComponents';
import ResponsiveTable from '@site/src/components/ResponsiveTable';
import {
  BenchmarkRace,
  BenchmarkResults,
} from '@site/src/components/BenchmarkResults';
import {BloodStamp, OutArrow} from '@site/src/components/BloodPrimitives';
import {BudgetLab} from '@site/src/components/BudgetLab';
import {Changelog} from '@site/src/components/Changelog';
import {DaemonLab} from '@site/src/components/DaemonLab';
import * as DocFigures from '@site/src/components/DocFigures';
import {DocTitle} from '@site/src/components/DocTitle';
import {GroundPrint} from '@site/src/components/GroundPrint';
import {QueryLab} from '@site/src/components/QueryLab';

export default {
  ...MDXComponents,
  ...DocFigures,
  h1: DocTitle,
  table: ResponsiveTable,
  BenchmarkRace,
  BenchmarkResults,
  BloodStamp,
  BudgetLab,
  Changelog,
  DaemonLab,
  GroundPrint,
  OutArrow,
  QueryLab,
};
