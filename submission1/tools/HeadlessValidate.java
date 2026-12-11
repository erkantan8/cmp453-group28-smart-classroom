import java.io.File;
import java.util.Map;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.EAnnotation;
import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EClassifier;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.EOperation;
import org.eclipse.emf.ecore.EPackage;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.emf.ecore.xmi.impl.EcoreResourceFactoryImpl;
import org.eclipse.emf.ecore.xmi.impl.XMIResourceFactoryImpl;
import org.eclipse.ocl.pivot.internal.delegate.OCLDelegateDomain;
import org.eclipse.ocl.pivot.model.OCLstdlib;
import org.eclipse.ocl.xtext.essentialocl.EssentialOCLStandaloneSetup;
import org.eclipse.ocl.xtext.oclinecore.OCLinEcoreStandaloneSetup;

/**
 * Validates classroom.ecore and the example models outside the Eclipse UI, with the same
 * EMF Diagnostician + OCL Pivot validation delegate that "Validate" uses in the IDE.
 * Usage: java HeadlessValidate <classroom.ecore> <model.xmi>...
 */
public class HeadlessValidate {

    public static void main(String[] args) throws Exception {
        OCLstdlib.install();
        EssentialOCLStandaloneSetup.doSetup();
        OCLinEcoreStandaloneSetup.doSetup();

        ResourceSet rs = new ResourceSetImpl();
        Map<String, Object> f = rs.getResourceFactoryRegistry().getExtensionToFactoryMap();
        f.put("ecore", new EcoreResourceFactoryImpl());
        f.put("xmi", new XMIResourceFactoryImpl());
        OCLDelegateDomain.initialize(rs);

        // ---- metamodel
        URI ecoreUri = URI.createFileURI(new File(args[0]).getAbsolutePath());
        Resource ecore = rs.getResource(ecoreUri, true);
        EPackage pkg = (EPackage) ecore.getContents().get(0);
        rs.getPackageRegistry().put(pkg.getNsURI(), pkg);
        System.out.println("== " + args[0]);
        report(Diagnostician.INSTANCE.validate(pkg));

        // ---- parse every invariant / operation body on its own, to report syntax/type errors clearly
        org.eclipse.ocl.pivot.utilities.OCL ocl = org.eclipse.ocl.pivot.utilities.OCL.newInstance(rs);
        int ok = 0, bad = 0;
        for (EClassifier c : pkg.getEClassifiers()) {
            if (!(c instanceof EClass)) continue;
            EClass ec = (EClass) c;
            EAnnotation a = ec.getEAnnotation("http://www.eclipse.org/emf/2002/Ecore/OCL/Pivot");
            if (a != null) {
                for (Map.Entry<String, String> e : a.getDetails()) {
                    try {
                        ocl.createInvariant(ec, e.getValue());
                        ok++;
                    } catch (Exception ex) {
                        bad++;
                        System.out.println("  OCL PARSE ERROR " + ec.getName() + "::" + e.getKey() + "\n    " + ex.getMessage());
                    }
                }
            }
            for (EOperation op : ec.getEOperations()) {
                EAnnotation oa = op.getEAnnotation("http://www.eclipse.org/emf/2002/Ecore/OCL/Pivot");
                if (oa == null) continue;
                try {
                    ocl.createQuery(ec, oa.getDetails().get("body"));
                    ok++;
                } catch (Exception ex) {
                    bad++;
                    System.out.println("  OCL PARSE ERROR " + ec.getName() + "::" + op.getName() + "()\n    " + ex.getMessage());
                }
            }
        }
        System.out.println("  OCL expressions parsed: " + ok + " ok, " + bad + " failed");

        // ---- models: label objects the way the Sample Reflective Ecore Model Editor's Validate action does
        org.eclipse.emf.edit.provider.ComposedAdapterFactory af = new org.eclipse.emf.edit.provider.ComposedAdapterFactory(
                org.eclipse.emf.edit.provider.ComposedAdapterFactory.Descriptor.Registry.INSTANCE);
        af.addAdapterFactory(new org.eclipse.emf.edit.provider.ReflectiveItemProviderAdapterFactory());
        final org.eclipse.emf.edit.provider.AdapterFactoryItemDelegator labels =
                new org.eclipse.emf.edit.provider.AdapterFactoryItemDelegator(af);
        Diagnostician diagnostician = new Diagnostician() {
            @Override
            public String getObjectLabel(EObject eObject) {
                return labels.getText(eObject);
            }
        };
        for (int i = 1; i < args.length; i++) {
            Resource r = rs.getResource(URI.createFileURI(new File(args[i]).getAbsolutePath()), true);
            System.out.println("\n== " + args[i]);
            for (EObject root : r.getContents()) {
                report(diagnostician.validate(root));
            }
        }
        ocl.dispose();
    }

    private static void report(Diagnostic d) {
        if (d.getSeverity() == Diagnostic.OK) {
            System.out.println("  Validation completed successfully (no problems)");
            return;
        }
        int n = 0;
        for (Diagnostic c : d.getChildren()) {
            n++;
            System.out.println("  [" + sev(c.getSeverity()) + "] " + c.getMessage());
            for (Diagnostic cc : c.getChildren()) {
                System.out.println("      " + cc.getMessage());
            }
        }
        System.out.println("  -> " + n + " problem(s)");
    }

    private static String sev(int s) {
        switch (s) {
            case Diagnostic.ERROR: return "ERROR";
            case Diagnostic.WARNING: return "WARNING";
            case Diagnostic.INFO: return "INFO";
            default: return "OK";
        }
    }
}
