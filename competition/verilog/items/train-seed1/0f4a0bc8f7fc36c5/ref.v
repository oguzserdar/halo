module stage_6c3a77 (
    input clk,
    input rst_n,
    input en,
    output reg [2:0] count,
    output wrap
);
  reg t;
  wire last = (count == 3'd4);
  always @(posedge clk) begin
    if (!rst_n) begin count <= 3'd0; t <= 1'b0; end
    else begin
      t <= en && last;
      if (en) count <= last ? 3'd0 : count + 1'b1;
    end
  end
  assign wrap = t;
endmodule
