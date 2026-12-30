<script>
  let { data } = $props();
  let selected = $state(0);
  let nights = $derived(selected ? 100 : 200);
  let measure = $derived(data.demo[selected]);
  const descriptions = {
    'how-it-works': 'From an OpenAPI field to a business definition an agent can use.',
    operations: 'Tell a simulation from a publication before you call.',
    profile: 'The rules for numbers, missing values, changes and operations.',
    'hotel-example': 'The rules at work in a hotel revenue management system.',
    checks: 'Run the linter and see which changes break a contract.',
    contributing: 'Report a problem, or propose a rule or a concept.',
    example: 'Follow a hotel metric from daily values to a period total.',
  };
</script>

<svelte:head><title>Semantic API</title></svelte:head>
<section class="hero">
  <div class="intro">
    <div class="eyebrow"><span class="dot"></span> Interoperability profile · Draft 0.1</div>
    {@html data.intro.html}
  </div>
  <section class="demo" aria-label="Interactive RevPAR example">
    <div class="demohead">
      <span class="eyebrow">RevPAR calculator</span><span>Synthetic data</span>
    </div>
    <p>One 100-room hotel. Two nights.<br />Only Friday has bookings.</p>
    <div class="toggle" role="group" aria-label="Which nights to include">
      {#each ['All nights', 'Nights with bookings'] as option, i}
        <button aria-pressed={selected === i} onclick={() => (selected = i)}>{option}</button>
      {/each}
    </div>
    <div class="nights" aria-hidden="true">
      {#each ['Fri', 'Sat'] as day, i}
        <div class={{ omitted: i === 1 && selected === 1 }}>
          <span>{day}</span>
          <div class="blocks"></div>
          <b>{i === 1 && selected === 1 ? 'Excluded' : '100 rooms'}</b>
        </div>
      {/each}
    </div>
    <div class="formula" aria-live="polite">
      <div><small>Revenue</small>$12,000</div>
      <span>÷</span>
      <div><small>Room nights</small>{nights}</div>
      <span>=</span>
      <div class="result"><small>RevPAR</small>${12000 / nights}</div>
    </div>
    <details>
      <summary>Inspect the concept</summary>
      <code>{measure.id}</code>
      <p>{measure.definition}</p>
      <small>Denominator</small><code>{measure.denominator}</code>
    </details>
  </section>
</section>
<section class="guide">
  <h2>Explore the profile</h2>
  <div class="cards">
    {#each data.navigation as item, i}
      <a href={item.href}
        ><span class="eyebrow">0{i + 1} <b>↗</b></span><strong>{item.label}</strong>
        {#if descriptions[item.key]}<span>{descriptions[item.key]}</span>{/if}
      </a>
    {/each}
  </div>
</section>
