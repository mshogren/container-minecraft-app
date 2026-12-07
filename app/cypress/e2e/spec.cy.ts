// The details page reads a server's status once, when it loads, and does not
// poll. Under Kubernetes the pod takes a while to start (image pull) and its
// status settles a little after the mutation, so reload the page until the
// expected status is shown rather than reading a single snapshot.
function reloadUntilStatus(expected: string, attempts = 80) {
  cy.get('body').then(($body) => {
    const shown = Array.from($body.find('td')).some(
      (td) => td.textContent?.trim() === expected,
    );
    if (shown) {
      return;
    }
    expect(attempts, `waiting for status ${expected}`).to.be.greaterThan(0);
    cy.wait(3000);
    cy.reload();
    reloadUntilStatus(expected, attempts - 1);
  });
}

describe('splash screen', () => {
  it('opens', () => {
    cy.visit('/');
  });
});

describe('servers list', () => {
  it('opens', () => {
    cy.visit('/servers');
  });
});

describe('server add', () => {
  const stoppedText = 'Unavailable';

  const cleanup = (name: string) => {
    cy.task('cleanupServer', {
      name,
      kubernetes: Boolean(Cypress.expose('kubernetes')),
    });
  };

  it('opens', () => {
    cy.visit('/servers/add');
  });

  it('adds a vanilla server', () => {
    const name = 'cypress-vanilla-test';
    cy.visit('/servers/add');

    cy.get('select').select('vanilla');
    cy.location().should((location) => {
      expect(location.pathname).to.eq('/servers/add/vanilla');
    });

    cy.get('input').first().type(name);
    cy.get('div .input-container option').first().click();
    cy.get('button').contains('Add').click();

    cy.get('button').contains('OK').click();
    cy.location().should((location) => {
      expect(location.pathname).to.eq('/servers');
    });

    cy.get('tr').contains(name).get('a').contains('Details').click();
    reloadUntilStatus('Available');
    cy.get('button').contains('Stop').click();
    reloadUntilStatus(stoppedText);

    cleanup(name);
  });

  it('adds a curseforge server', () => {
    const name = 'cypress-curse-test';
    cy.visit('/servers/add');

    cy.get('select').select('curse');
    cy.location().should((location) => {
      expect(location.pathname).to.eq('/servers/add/curse');
    });

    cy.get('input').first().type(name);
    cy.get('div .input-container option').first().click();
    cy.get('button').contains('Add').click();

    cy.get('button').contains('OK').click();
    cy.location().should((location) => {
      expect(location.pathname).to.eq('/servers');
    });

    cy.get('tr').contains(name).get('a').contains('Details').click();
    reloadUntilStatus('Available');
    cy.get('button').contains('Stop').click();
    reloadUntilStatus(stoppedText);

    cleanup(name);
  });
});
