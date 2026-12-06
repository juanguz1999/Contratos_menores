/*
 * Decompiled with CFR 0.152.
 * 
 * Could not load the following classes:
 *  X
 *  eu.europa.esig.dss.alert.exception.AlertException
 *  eu.europa.esig.dss.cades.signature.CAdESTimestampParameters
 *  eu.europa.esig.dss.enumerations.CertificationPermission
 *  eu.europa.esig.dss.enumerations.DigestAlgorithm
 *  eu.europa.esig.dss.enumerations.SignatureLevel
 *  eu.europa.esig.dss.enumerations.SignaturePackaging
 *  eu.europa.esig.dss.enumerations.SignerTextHorizontalAlignment
 *  eu.europa.esig.dss.enumerations.SignerTextPosition
 *  eu.europa.esig.dss.enumerations.VisualSignatureRotation
 *  eu.europa.esig.dss.model.DSSDocument
 *  eu.europa.esig.dss.model.DSSException
 *  eu.europa.esig.dss.model.FileDocument
 *  eu.europa.esig.dss.model.SignatureValue
 *  eu.europa.esig.dss.model.ToBeSigned
 *  eu.europa.esig.dss.model.x509.CertificateToken
 *  eu.europa.esig.dss.pades.DSSFileFont
 *  eu.europa.esig.dss.pades.DSSFont
 *  eu.europa.esig.dss.pades.PAdESSignatureParameters
 *  eu.europa.esig.dss.pades.PAdESTimestampParameters
 *  eu.europa.esig.dss.pades.SignatureFieldParameters
 *  eu.europa.esig.dss.pades.SignatureImageParameters
 *  eu.europa.esig.dss.pades.SignatureImageTextParameters
 *  eu.europa.esig.dss.pades.signature.PAdESService
 *  eu.europa.esig.dss.pades.validation.PDFDocumentValidator
 *  eu.europa.esig.dss.service.NonceSource
 *  eu.europa.esig.dss.service.SecureRandomNonceSource
 *  eu.europa.esig.dss.service.http.commons.HostConnection
 *  eu.europa.esig.dss.service.http.commons.TimestampDataLoader
 *  eu.europa.esig.dss.service.http.commons.UserCredentials
 *  eu.europa.esig.dss.service.tsp.OnlineTSPSource
 *  eu.europa.esig.dss.spi.client.http.DataLoader
 *  eu.europa.esig.dss.spi.tsl.TrustedListsCertificateSource
 *  eu.europa.esig.dss.spi.x509.CommonCertificateSource
 *  eu.europa.esig.dss.spi.x509.tsp.TSPSource
 *  eu.europa.esig.dss.token.DSSPrivateKeyEntry
 *  eu.europa.esig.dss.token.MSCAPISignatureToken
 *  eu.europa.esig.dss.token.SignatureTokenConnection
 *  eu.europa.esig.dss.validation.AdvancedSignature
 *  eu.europa.esig.dss.validation.CertificateVerifier
 *  eu.europa.esig.dss.validation.CommonCertificateVerifier
 *  eu.europa.esig.dss.validation.timestamp.TimestampToken
 *  l
 *  org.apache.hc.core5.http.HttpHost
 *  org.apache.pdfbox.pdmodel.PDDocument
 *  org.slf4j.Logger
 *  org.slf4j.LoggerFactory
 */
import eu.europa.esig.dss.alert.exception.AlertException;
import eu.europa.esig.dss.cades.signature.CAdESTimestampParameters;
import eu.europa.esig.dss.enumerations.CertificationPermission;
import eu.europa.esig.dss.enumerations.DigestAlgorithm;
import eu.europa.esig.dss.enumerations.SignatureLevel;
import eu.europa.esig.dss.enumerations.SignaturePackaging;
import eu.europa.esig.dss.enumerations.SignerTextHorizontalAlignment;
import eu.europa.esig.dss.enumerations.SignerTextPosition;
import eu.europa.esig.dss.enumerations.VisualSignatureRotation;
import eu.europa.esig.dss.model.DSSDocument;
import eu.europa.esig.dss.model.DSSException;
import eu.europa.esig.dss.model.FileDocument;
import eu.europa.esig.dss.model.SignatureValue;
import eu.europa.esig.dss.model.ToBeSigned;
import eu.europa.esig.dss.model.x509.CertificateToken;
import eu.europa.esig.dss.pades.DSSFileFont;
import eu.europa.esig.dss.pades.DSSFont;
import eu.europa.esig.dss.pades.PAdESSignatureParameters;
import eu.europa.esig.dss.pades.PAdESTimestampParameters;
import eu.europa.esig.dss.pades.SignatureFieldParameters;
import eu.europa.esig.dss.pades.SignatureImageParameters;
import eu.europa.esig.dss.pades.SignatureImageTextParameters;
import eu.europa.esig.dss.pades.signature.PAdESService;
import eu.europa.esig.dss.pades.validation.PDFDocumentValidator;
import eu.europa.esig.dss.service.NonceSource;
import eu.europa.esig.dss.service.SecureRandomNonceSource;
import eu.europa.esig.dss.service.http.commons.HostConnection;
import eu.europa.esig.dss.service.http.commons.TimestampDataLoader;
import eu.europa.esig.dss.service.http.commons.UserCredentials;
import eu.europa.esig.dss.service.tsp.OnlineTSPSource;
import eu.europa.esig.dss.spi.client.http.DataLoader;
import eu.europa.esig.dss.spi.tsl.TrustedListsCertificateSource;
import eu.europa.esig.dss.spi.x509.CommonCertificateSource;
import eu.europa.esig.dss.spi.x509.tsp.TSPSource;
import eu.europa.esig.dss.token.DSSPrivateKeyEntry;
import eu.europa.esig.dss.token.MSCAPISignatureToken;
import eu.europa.esig.dss.token.SignatureTokenConnection;
import eu.europa.esig.dss.validation.AdvancedSignature;
import eu.europa.esig.dss.validation.CertificateVerifier;
import eu.europa.esig.dss.validation.CommonCertificateVerifier;
import eu.europa.esig.dss.validation.timestamp.TimestampToken;
import java.awt.Color;
import java.io.File;
import java.security.cert.X509Certificate;
import java.util.Date;
import java.util.List;
import java.util.regex.Pattern;
import org.apache.hc.core5.http.HttpHost;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import pe.gob.pcm.sgtd.firmaperu.lib.dto.SignatureParameters;

/*
 * Duplicate member names - consider using --renamedupmembers true
 */
public class t {
    private static final Logger a = LoggerFactory.getLogger(t.class);
    private final SignatureParameters a;
    private DSSPrivateKeyEntry a;
    private SignatureTokenConnection a;
    private CertificateToken a;
    private CertificateToken[] a;
    private TrustedListsCertificateSource a;
    private CommonCertificateVerifier a;
    private X a;
    public boolean a;
    public String a;
    public String b;

    public t(SignatureParameters signatureParameters, X x) {
        this.a = signatureParameters;
        this.a = x;
        this.a = null;
    }

    public final void a() {
        try {
            Exception exception;
            String string;
            Object object;
            Object object2;
            Object object32;
            t t2 = this;
            Object object4 = Pattern.compile(".*" + t2.a.getCertificateFilter().toLowerCase() + ".*");
            t2.a = new MSCAPISignatureToken();
            for (Object object32 : t2.a.getKeys()) {
                if (object32 == null || !((Pattern)object4).matcher(object32.getCertificate().getCertificate().getSubjectDN().getName().toLowerCase() + " " + object32.getCertificate().getCertificate().getSerialNumber().toString() + " " + object32.getCertificate().getCertificate().getSerialNumber().toString(16).toLowerCase()).matches()) continue;
                t2.a = object32;
                break;
            }
            if (t2.a != null) {
                if (!g.a(t2.a.getCertificate().getCertificate())) {
                    a.warn("El certificado digital no es un certificado de no repudio.");
                    throw new Exception("El certificado digital no es un certificado de no repudio.");
                }
            } else {
                a.warn("No se encontr\u00f3 un certificado digital con CN o serie " + t2.a.getCertificateFilter());
                throw new Exception("No se encontr\u00f3 un certificado digital con CN o serie " + t2.a.getCertificateFilter());
            }
            this.b();
            t2 = this;
            object4 = g.a(new File(t2.a.getDocumentToSign()));
            if (object4 != null) {
                throw new Exception((String)object4);
            }
            CertificateToken[] certificateTokenArray = new Date();
            object32 = t2.a.getSignatureReason();
            PAdESSignatureParameters pAdESSignatureParameters = new PAdESSignatureParameters();
            pAdESSignatureParameters.setDigestAlgorithm(DigestAlgorithm.SHA256);
            pAdESSignatureParameters.setSignaturePackaging(g.a(t2.a.getSignatureFormat(), t2.a.getSignaturePackaging()));
            pAdESSignatureParameters.setReason((String)object32);
            pAdESSignatureParameters.setContactInfo(t2.a.getContactInfo());
            pAdESSignatureParameters.setSignerName(g.a(t2.a.getCertificate().getCertificate()));
            pAdESSignatureParameters.setLocation(g.a());
            pAdESSignatureParameters.setSigningCertificate(t2.a);
            pAdESSignatureParameters.setCertificateChain(t2.a);
            if (t2.a.isCertificationSignature()) {
                t2.a.v = "S\u00ed";
                try {
                    object4 = PDDocument.load((File)new File(t2.a.getDocumentToSign()));
                    object2 = null;
                    try {
                        if (!object4.getSignatureDictionaries().isEmpty()) {
                            a.warn("No se puede firmar con opci\u00f3n de \u00fanico firmante, el documento a firmar ya contiene por lo menos una firma digital: " + t2.a.getDocumentToSign());
                            throw new Exception("No se puede firmar con opci\u00f3n de \u00fanico firmante, el documento a firmar ya contiene por lo menos una firma digital.");
                        }
                        pAdESSignatureParameters.setPermission(CertificationPermission.MINIMAL_CHANGES_PERMITTED);
                        object4.close();
                    }
                    catch (Throwable throwable) {
                        Throwable throwable2 = throwable;
                        object2 = throwable;
                        throw throwable2;
                    }
                    finally {
                        if (object4 != null) {
                            if (object2 != null) {
                                try {
                                    object4.close();
                                }
                                catch (Throwable throwable) {
                                    ((Throwable)object2).addSuppressed(throwable);
                                }
                            } else {
                                object4.close();
                            }
                        }
                    }
                }
                catch (Exception exception2) {
                    throw new Exception(exception2.getMessage());
                }
            }
            if (t2.a.getSignatureStyle() > 0) {
                a.info("Creando representaci\u00f3n gr\u00e1fica de la firma.");
                object4 = new SignatureImageTextParameters();
                object2 = new DSSFileFont(t2.getClass().getResourceAsStream("/fonts/OpenSansRegular.ttf"));
                object2.setSize((float)t2.a.getStampTextSize());
                object4.setFont((DSSFont)object2);
                object4.setBackgroundColor(new Color(255, 255, 255, 0));
                object4.setTextColor(new Color(0, 0, 0));
                object = "Firmado digitalmente por:\n" + g.a(g.a(t2.a.getCertificate().getCertificate(), "CN="), t2.a.getStampWordWrap() - 4);
                object32 = "Motivo: ".concat(String.valueOf(object32));
                certificateTokenArray = "Fecha: " + g.a((Date)certificateTokenArray);
                string = g.a((String)object + "\n" + (String)object32 + "\n" + (String)certificateTokenArray, t2.a.getStampWordWrap());
                object4.setText(string);
                exception = new SignatureFieldParameters();
                exception.setOriginX(t2.a.getPositionx());
                exception.setOriginY(t2.a.getPositiony());
                exception.setPage(t2.a.getStampPage());
                object4.setPadding(0.0f);
                certificateTokenArray = new SignatureImageParameters();
                certificateTokenArray.setFieldParameters((SignatureFieldParameters)exception);
                certificateTokenArray.setBackgroundColor(new Color(255, 255, 255, 0));
                certificateTokenArray.setZoom(31);
                certificateTokenArray.setRotation(VisualSignatureRotation.AUTOMATIC);
                switch (t2.a.getSignatureStyle()) {
                    case 1: {
                        object4.setSignerTextPosition(SignerTextPosition.RIGHT);
                        certificateTokenArray.setTextParameters((SignatureImageTextParameters)object4);
                        certificateTokenArray.setImage((DSSDocument)new FileDocument(t2.a.getImageToStamp()));
                        break;
                    }
                    case 2: {
                        object4.setSignerTextPosition(SignerTextPosition.BOTTOM);
                        object4.setSignerTextHorizontalAlignment(SignerTextHorizontalAlignment.LEFT);
                        certificateTokenArray.setTextParameters((SignatureImageTextParameters)object4);
                        certificateTokenArray.setImage((DSSDocument)new FileDocument(t2.a.getImageToStamp()));
                        break;
                    }
                    case 3: {
                        certificateTokenArray.setImage((DSSDocument)new FileDocument(t2.a.getImageToStamp()));
                        object4.setText(" ");
                        object4.setSignerTextPosition(SignerTextPosition.LEFT);
                        certificateTokenArray.setTextParameters((SignatureImageTextParameters)object4);
                        break;
                    }
                    case 4: {
                        certificateTokenArray.setTextParameters((SignatureImageTextParameters)object4);
                        break;
                    }
                    default: {
                        object4.setSignerTextPosition(SignerTextPosition.RIGHT);
                        certificateTokenArray.setTextParameters((SignatureImageTextParameters)object4);
                        certificateTokenArray.setImage((DSSDocument)new FileDocument(t2.a.getImageToStamp()));
                    }
                }
                pAdESSignatureParameters.setImageParameters((SignatureImageParameters)certificateTokenArray);
            }
            switch (t2.a.getSignatureLevel()) {
                case "B": {
                    pAdESSignatureParameters.setSignatureLevel(SignatureLevel.PAdES_BASELINE_B);
                    a.info("Formato y nivel de firma: PAdES_BASELINE_B");
                    break;
                }
                case "T": {
                    pAdESSignatureParameters.setSignatureLevel(SignatureLevel.PAdES_BASELINE_T);
                    a.info("Formato y nivel de firma: PAdES_BASELINE_T");
                    break;
                }
                case "LTA": {
                    pAdESSignatureParameters.setSignatureLevel(SignatureLevel.PAdES_BASELINE_LTA);
                    a.info("Formato y nivel de firma: PAdES_BASELINE_LTA");
                    break;
                }
                default: {
                    pAdESSignatureParameters.setSignatureLevel(SignatureLevel.PAdES_BASELINE_B);
                    a.info("Formato y nivel de firma: PAdES_BASELINE_B");
                    t2.a.setSignatureLevel("B");
                }
            }
            t2.a.j = t2.a.getSignatureLevel();
            t2.a.l = pAdESSignatureParameters.getSignaturePackaging().equals((Object)SignaturePackaging.ENVELOPED) || pAdESSignatureParameters.getSignaturePackaging().equals((Object)SignaturePackaging.ENVELOPING) ? "S\u00ed" : "No";
            object4 = new PAdESService((CertificateVerifier)t2.a);
            if (pAdESSignatureParameters.getSignatureLevel() != SignatureLevel.PAdES_BASELINE_B) {
                a.info("La firma se generar\u00e1 usando TSA: " + t2.a.getWebTsa());
                PAdESTimestampParameters pAdESTimestampParameters = new PAdESTimestampParameters();
                pAdESTimestampParameters.setDigestAlgorithm(DigestAlgorithm.SHA256);
                pAdESSignatureParameters.setArchiveTimestampParameters((CAdESTimestampParameters)pAdESTimestampParameters);
                pAdESSignatureParameters.setContentTimestampParameters((CAdESTimestampParameters)pAdESTimestampParameters);
                pAdESSignatureParameters.setSignatureTimestampParameters((CAdESTimestampParameters)pAdESTimestampParameters);
                object = new OnlineTSPSource(t2.a.getWebTsa());
                object.setNonceSource((NonceSource)new SecureRandomNonceSource());
                object32 = new TimestampDataLoader();
                if (!t2.a.getUserTsa().equals("") && !t2.a.getPasswordTsa().equals("")) {
                    certificateTokenArray = new HttpHost(t2.a.getWebTsa());
                    string = new HostConnection();
                    string.setHost(certificateTokenArray.getHostName());
                    exception = new UserCredentials();
                    exception.setUsername(t2.a.getUserTsa());
                    exception.setPassword(t2.a.getPasswordTsa());
                    object32.addAuthentication((HostConnection)string, (UserCredentials)exception);
                }
                object.setDataLoader((DataLoader)object32);
                object4.setTspSource((TSPSource)object);
            }
            File file = new File(t2.a.getDocumentToSign());
            object = g.a(file, t2.a.getGd());
            try {
                a.info("Generando la informaci\u00f3n para firmar.");
                object32 = object4.getDataToSign(object, pAdESSignatureParameters);
            }
            catch (DSSException dSSException) {
                throw new Exception(dSSException.getMessage());
            }
            try {
                a.info("Se est\u00e1 enviando la informaci\u00f3n para firmar al m\u00f3dulo criptogr\u00e1fico.");
                certificateTokenArray = t2.a.sign((ToBeSigned)object32, pAdESSignatureParameters.getDigestAlgorithm(), t2.a);
                a.info("Se recibi\u00f3 la informaci\u00f3n firmada del m\u00f3dulo criptogr\u00e1fico.");
            }
            catch (DSSException dSSException) {
                a.error(dSSException.getMessage());
                throw new Exception("Operaci\u00f3n de firma digital cancelada.");
            }
            try {
                a.info("Insertando la firma en el documento.");
                try {
                    string = object4.signDocument(object, pAdESSignatureParameters, (SignatureValue)certificateTokenArray);
                }
                catch (Exception exception3) {
                    exception = exception3;
                    if (exception3 instanceof AlertException) {
                        g.a();
                        string = object4.signDocument(object, pAdESSignatureParameters, (SignatureValue)certificateTokenArray);
                    }
                    if (exception.getMessage().contains("not enough space")) {
                        pAdESSignatureParameters.setContentSize(18944);
                        string = object4.signDocument(object, pAdESSignatureParameters, (SignatureValue)certificateTokenArray);
                    }
                    throw new Exception(exception.getMessage());
                }
                if (pAdESSignatureParameters.getSignatureLevel() != SignatureLevel.PAdES_BASELINE_B) {
                    exception = new PDFDocumentValidator((DSSDocument)string);
                    exception.setCertificateVerifier((CertificateVerifier)t2.a);
                    List list = exception.getSignatures();
                    List list2 = ((AdvancedSignature)list.get(list.size() - 1)).getSignatureTimestamps();
                    object4 = (TimestampToken)list2.get(list2.size() - 1);
                    certificateTokenArray = t2.a(((CertificateToken)object4.getCertificates().get(object4.getCertificates().size() - 1)).getCertificate());
                    a.warn("\u00daltima firma de sello de tiempo: " + g.a(object4.getGenerationTime()));
                    if (certificateTokenArray.length == 1) {
                        t2.a.u = g.b(certificateTokenArray[0].getCertificate(), "CN=");
                        t2.a.t = "Sin especificar";
                    } else {
                        t2.a.u = g.b(certificateTokenArray[0].getCertificate(), "CN=");
                        t2.a.t = g.a(certificateTokenArray[certificateTokenArray.length - 1].getCertificate(), "CN=");
                    }
                } else {
                    t2.a.u = "Sin especificar";
                    t2.a.t = "Sin especificar";
                }
            }
            catch (DSSException dSSException) {
                a.warn("Error al generar el documento con la informaci\u00f3n firmada.");
                throw new Exception(dSSException.getMessage());
            }
            t2.b = g.a(t2.a.getSignatureFormat(), t2.a.getSignaturePackaging(), file.getParent(), file.getName());
            string.save(t2.b);
            a.info("EL documento fue firmado satisfactoriamente.");
            t2.a.m = g.b(file.getName());
            l.a((X)t2.a);
            this.a = true;
            return;
        }
        catch (Exception exception) {
            this.a = false;
            this.a = exception.getMessage();
            return;
        }
    }

    private void b() {
        File file = g.a();
        a.info("Ruta de archivos temporales: " + file.getPath());
        a.info("Obteniendo el certificado de firma.");
        this.a = this.a.getCertificate();
        a.info("Certificado de firma con CN: " + g.a(this.a.getCertificate(), "CN="));
        a.info("Cargando ruta de certificaci\u00f3n.");
        this.a = g.a(this.a.getCertificateChain(), this.a.getCertificate().getCertificate());
        file = new CommonCertificateSource();
        Object object = this.a;
        int n = this.a.length;
        for (int i = 0; i < n; ++i) {
            CertificateToken certificateToken = object[i];
            file.addCertificate(certificateToken);
        }
        this.a = g.a(this.a.getWebTsl(), this.a.isVerifyTsl());
        a.info("Validando certificados de la ruta de certificaci\u00f3n.");
        object = g.a(this.a, (CommonCertificateSource)file, this.a);
        if (!((String)object).equals("")) {
            a.warn("Ruta de certificaci\u00f3n no correcta.");
            throw new Exception(((String)object).replace(", ", "\n"));
        }
        a.info("Certificados v\u00e1lidos.");
        this.a = g.a(this.a);
        this.a.i = "PAdES";
        this.a.n = "MSCAPI";
        if (this.a.length == 1) {
            this.a.s = g.b(this.a[0].getCertificate(), "CN=");
            this.a.r = "Sin especificar";
            return;
        }
        this.a.s = g.b(this.a[0].getCertificate(), "CN=");
        this.a.r = g.a(this.a[this.a.length - 1].getCertificate(), "CN=");
    }

    private CertificateToken[] a(X509Certificate x509Certificate) {
        a.info("Validando el certificado de la TSA.");
        x509Certificate = new CertificateToken(x509Certificate);
        a.info("El Certificado TSA es " + g.a(x509Certificate.getCertificate(), "CN="));
        CertificateToken[] certificateTokenArray = g.a(null, x509Certificate.getCertificate());
        CommonCertificateSource commonCertificateSource = new CommonCertificateSource();
        Object object = certificateTokenArray;
        int n = certificateTokenArray.length;
        for (int i = 0; i < n; ++i) {
            CertificateToken certificateToken = object[i];
            commonCertificateSource.addCertificate(certificateToken);
        }
        object = g.a(this.a, commonCertificateSource, (CertificateToken)x509Certificate);
        if (!((String)object).equals("")) {
            throw new Exception(((String)object).replace(", ", "\n"));
        }
        a.info("El certificado de la TSA es v\u00e1lido.");
        return certificateTokenArray;
    }
}
