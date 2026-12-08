module unit_69b27c (
    input clk,
    input srst,
    input enable,
    input bit_in,
    output reg [6:0] word
);
  always @(posedge clk) begin
    if (srst) word <= 7'd0;
    else if (enable) word <= {word[5:0], bit_in};
  end
endmodule
