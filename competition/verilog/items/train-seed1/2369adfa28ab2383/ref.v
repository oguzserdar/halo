module engine_fdc52f (
    input clk,
    input srst,
    input step,
    input set,
    input [8:0] init,
    output reg [8:0] out
);
  always @(posedge clk) begin
    if (srst) out <= 9'd33;
    else if (set) out <= init;
    else if (step) out <= {out[0], out[8:1]} ^ ({9{out[0]}} & 9'b001010000);
  end
endmodule
