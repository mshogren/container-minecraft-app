// The details page reads a server's status once when it loads and does not
// poll, and its control is the Start/Stop button. Docker starts a container
// fast enough that the first read is right; a cluster pulls the Minecraft
// image first, so reload until the page shows the expected control. Wait for
// the details table each time, so the check never races the render.
function reloadUntilButton(label: string, attempts = 60) {
  cy.get('table.vertical-table', { timeout: 30000 }).then(() => {
    const shown = Cypress.$('button')
      .toArray()
      .some((button) => button.textContent?.trim() === label);
    if (shown) {
      return;
    }
    expect(attempts, `waiting for the ${label} button`).to.be.greaterThan(0);
    cy.wait(3000);
    cy.reload();
    reloadUntilButton(label, attempts - 1);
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
    reloadUntilButton('Stop');
    cy.get('button').contains('Stop').click();
    reloadUntilButton('Start');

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
    reloadUntilButton('Stop');
    cy.get('button').contains('Stop').click();
    reloadUntilButton('Start');

    cleanup(name);
  });
});
