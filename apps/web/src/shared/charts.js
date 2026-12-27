import { use } from 'echarts/core'
import { BarChart, LineChart, RadarChart, TreemapChart } from 'echarts/charts'
import { CanvasRenderer } from 'echarts/renderers'
import {
  DataZoomComponent, GridComponent, LegendComponent, MarkAreaComponent,
  MarkLineComponent, MarkPointComponent, TitleComponent, TooltipComponent,
  VisualMapComponent
} from 'echarts/components'

use([
  CanvasRenderer, BarChart, LineChart, RadarChart, TreemapChart, GridComponent, DataZoomComponent,
  LegendComponent, MarkAreaComponent, MarkLineComponent, MarkPointComponent,
  TitleComponent, TooltipComponent, VisualMapComponent
])

export { format, graphic, init } from 'echarts/core'
