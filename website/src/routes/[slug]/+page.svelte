<script>
  let { data } = $props();
  let page = $derived(data.page);
  let next = $derived(data.navigation[data.navigation.findIndex((p) => p.key === page.key) + 1]);
</script>

<svelte:head><title>{page.label} · Semantic API</title></svelte:head>
<div class="reader">
  <aside>
    <div class="eyebrow">Documentation</div>
    <nav aria-label="Documentation">
      {#each data.navigation as link}
        <a href={link.href} aria-current={page.key === link.key ? 'page' : undefined}
          >{link.label}</a
        >
      {/each}
    </nav>
    <a class="source" href={page.source}>View Markdown ↗</a>
  </aside>
  <article>
    {@html page.html}
    {#if next}<a class="next" href={next.href}>Next · {next.label} →</a>{/if}
  </article>
  <aside class="contents">
    <div class="eyebrow">On this page</div>
    <nav aria-label="On this page">
      {#each page.headings as h}
        <a href={'#' + h.id}>{h.label}</a>
      {/each}
    </nav>
  </aside>
</div>
