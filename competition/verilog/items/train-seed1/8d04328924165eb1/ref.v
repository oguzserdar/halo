module unit_fa336f (
    input clk,
    input clr_n,
    input ce,
    output reg [8:0] value
);
  wire fb = value[0] ^ value[2] ^ value[6] ^ value[8];
  always @(posedge clk) begin
    if (!clr_n) value <= 9'd129;
    else if (ce) value <= {value[7:0], fb};
  end
endmodule
