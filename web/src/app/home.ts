import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DEMO } from './mode';

@Component({
  selector: 'app-home',
  imports: [RouterLink],
  template: `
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
          (etrain.info). They are not CRIS, NTES or RTIS data and have not been checked against them.
        </li>
        <li>
          <strong>Not a list of causes.</strong> The records hold delays only, with no reason for them. A stretch
          that loses time is a place to ask questions, not a judgement on any team.
        </li>
        <li><strong>Not live.</strong> It does not follow trains in real time and is not for running trains.</li>
      </ul>
    </section>

    <section class="card home">
      <h3>With RTIS data</h3>
      <p>
        RTIS records a locomotive's position about every 30 seconds. With it, the same approach could show where
        inside a stretch a train was held and for how long, rather than only the time lost between two stations.
        The Centre of Excellence at CRIS lists a related use case, "mid-section detention of trains"
        (<a href="https://cris.org.in/" target="_blank" rel="noopener">CRIS website</a>). This tool is a small
        public-data version of that idea, not part of it.
      </p>
    </section>
  `,
})
export class Home {
  readonly demo = DEMO;
}
