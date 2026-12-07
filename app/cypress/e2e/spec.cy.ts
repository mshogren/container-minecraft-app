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
    // A server is Available once its container has started. Under Kubernetes
    // the cluster pulls the Minecraft image first, so allow it longer than the
    // default command timeout before the Stop button appears.
    cy.contains('td', /^Available$/, { timeout: 180000 });
    cy.get('button').contains('Stop').click();
    cy.contains(stoppedText);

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
    // A server is Available once its container has started. Under Kubernetes
    // the cluster pulls the Minecraft image first, so allow it longer than the
    // default command timeout before the Stop button appears.
    cy.contains('td', /^Available$/, { timeout: 180000 });
    cy.get('button').contains('Stop').click();
    cy.contains(stoppedText);

    cleanup(name);
  });
});
