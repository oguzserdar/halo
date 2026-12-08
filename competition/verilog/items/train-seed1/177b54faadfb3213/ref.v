module unit_b9a82e (
    input clk,
    input clr,
    input ce,
    input wr,
    input [7:0] d,
    output reg [7:0] value
);
  wire fb = value[0] ^ value[1] ^ value[5];
  always @(posedge clk) begin
    if (clr) value <= 8'd199;
    else if (wr) value <= d;
    else if (ce) value <= {fb, value[7:1]};
  end
endmodule
