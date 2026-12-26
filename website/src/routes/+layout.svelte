<script>
  import '@fontsource-variable/ibm-plex-sans';
  import '../style.css';
  let { data, children } = $props();
</script>

<a class="skip" href="#main">Skip to content</a>
<header>
  <div class="wrap bar">
    <a class="brand" href="/"><img src="/mark.svg" width="34" height="34" alt="" />Semantic API</a>
    <nav aria-label="Main">
      <a href="/profile/">Specification</a>
      <a href="/example/">Example</a>
      <a href="/checks/">Tests</a>
      <a href={data.repo}>GitHub ↗</a>
    </nav>
  </div>
</header>
<main class="wrap" id="main">{@render children()}</main>
<footer>
  <div class="wrap bar"><span>Duetto · Semantic API</span><span>Private draft · 0.1</span></div>
</footer>
