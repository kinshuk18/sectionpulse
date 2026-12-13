import { DecimalPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Headline } from './headline';
import { DEMO } from './mode';

@Component({
  selector: 'app-home',
  imports: [RouterLink, DecimalPipe],
  template: `
    @if (headline.figures(); as h) {
      <section class="headline" aria-label="Headline figures">
        <div class="card">
          <span class="figure">{{ h.recordsAnalysed / 1e6 | number: '1.1-1' }} million</span>
          station records analysed ({{ h.recordsAnalysed | number }}, Feb 2025 to Feb 2026)
        </div>
        <div class="card">
          <span class="figure">{{ h.credibleStretches | number }}</span>
          credible stretches ranked ({{ h.flaggedStretches | number }} more flagged as likely source-data errors)
        </div>
        <div class="card">
          <span class="figure">{{ h.test.mae_model_p50 | number: '1.1-1' }} vs {{ h.test.mae_carry_forward | number: '1.1-1' }} min</span>
          average forecast error against the simple guess "delay stays the same", on
          {{ h.test.n | number }} test forecasts
        </div>
      </section>
    }
    <section class="card home">
      <h2>Where do trains lose time between stations?</h2>
      <p class="lead">
        A train that leaves on time can still arrive late. The minutes are lost a little at a time, on the stretches
        between stations. This tool uses one year of public train-running records (February 2025 to February 2026)
        to show which stretches lose time most often, and to give a realistic range for how late a train may be
        further along its journey.
      </p>
      @if (demo) {
        <p class="note">This is a read-only copy with fixed figures. Nothing here is live.</p>
      }
    </section>

    <section class="card home">
      <h3>How to read each tab</h3>
      <ul>
        <li>
          <a routerLink="/map">Map</a>: each line is a stretch between two stations, coloured by the average
          minutes a train lost on it. Click a line or a name in the list to see that stretch day by day.
        </li>
        <li>
          <a routerLink="/summary">Summary</a>: whether the lost time sits in a few places or is spread out, and
          which months were worst.
        </li>
        <li>
          <a routerLink="/train">Train forecast</a>: for a train, the likely delay at later stations and how high it
          could reasonably go{{ demo ? ', checked against what actually happened on past journeys' : '' }}.
        </li>
      </ul>
    </section>

    <section class="card home">
      <h3>How a railway team could use this</h3>
      <p class="note">These are possibilities for discussion, not results that have been tested in operations.</p>
      <ul>
        <li>
          <strong>Controllers</strong> could use the list of stretches that lose time on most days as a short list
          of places worth a closer look.
        </li>
        <li>
          <strong>Timetable planners</strong> could compare the time lost on a stretch, month by month, with the
          time the timetable allows for it.
        </li>
        <li>
          <strong>Passengers</strong> could be given a realistic arrival range (a likely delay and how high it could
          go) instead of a single time.
        </li>
      </ul>
    </section>

    <section class="card home">
      <h3>What this is not</h3>
      <ul>
        <li>
          <strong>Not official data.</strong> The records were collected by a third party from a public website
          (etrain.info). They are not NTES or RTIS data and have not been checked against them.
        </li>
        <li>
          <strong>Not a list of causes.</strong> The records hold delays only, with no reason for them. A stretch
          that loses time is a place to ask questions, not a judgement on any team.
        </li>
        <li><strong>Not live.</strong> It does not follow trains in real time and is not for running trains.</li>
      </ul>
    </section>

    <section class="card home">
      <h3>With live locomotive GPS data (such as RTIS)</h3>
      <p>
        Live locomotive GPS feeds such as RTIS report a train's position every few seconds to a minute. With them,
        the same approach could show where inside a stretch a train was held and for how long, rather than only
        the time lost between two stations.
      </p>
    </section>
  `,
})
export class Home {
  readonly demo = DEMO;
  readonly headline = inject(Headline);
}
